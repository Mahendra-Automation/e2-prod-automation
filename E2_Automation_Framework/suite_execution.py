from case_runtime import ROOT, measure, report, send_report
from datetime import datetime
from itertools import groupby
from pathlib import Path
from run_logging import run_logger, safe_message, timestamp
from uuid import uuid4
import json
import logging


def case_source(fn):
    return f"{Path(fn.__code__.co_filename).name}:{fn.__code__.co_firstlineno}"


def enter_modules(logger, cases, region=None):
    for module, functions in groupby(cases, key=lambda fn: fn.__module__):
        first = next(functions)
        logger.info("Entered module %s region=%s first_case=%s source=%s",
                    module, region or "unconfigured", first.tc_id, case_source(first))
        yield first
        yield from functions


def log_case(logger, fn, ctx, variant=None):
    label = f"{fn.tc_id} region={ctx.region or 'unconfigured'}"
    if variant is not None:
        label += f" variant={variant}"
    ctx.logger = logger
    ctx.case_module = fn.__module__
    logger.info("Test to run: %s | %s | source=%s | started=%s",
                fn.__name__, label, case_source(fn), timestamp())
    result = measure(fn, ctx, logger=logger)
    level = {"PASS": logging.INFO, "BLOCKED": logging.WARNING, "FAIL": logging.ERROR}
    message = safe_message(result["message"], getattr(ctx, "log_secrets", ()))
    result["message"] = message
    logger.log(level[result["result"]],
               "%s | %s | finished=%s | elapsed=%.4fs | code=%s | %s",
               label, result["result"], timestamp(), result["duration_seconds"],
               result["code"] or "-", message)
    return result


def execute(rest, ui, email=None, region_name=None, *, require_all_regions=False):
    run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:8]}"
    log_path = ROOT / "logs" / f"{run_id}.log"
    with run_logger(log_path) as logger:
        logger.info("Run log: %s", log_path)
        logger.info("Start run region=%s REST cases=%d UI cases=%d",
                    region_name or ("all endpoints" if require_all_regions else "regions with credentials"),
                    len(rest), len(ui))
        try:
            return _execute(rest, ui, email, region_name, run_id, logger,
                            require_all_regions=require_all_regions)
        except (Exception, SystemExit) as exc:
            logger.error("Run stopped: %s", type(exc).__name__)
            raise


def _execute(rest, ui, email, region_name, run_id, logger, *, require_all_regions=False):
    from dotenv import load_dotenv
    load_dotenv(ROOT/".env")
    rows = []
    if rest:
        trace_path = ROOT / "reports/rest" / f"{run_id}.jsonl"
        trace_path.parent.mkdir(parents=True, exist_ok=True)
        logger.debug("REST trace: %s", trace_path)
        from rest_automation.config import load_config, populated_regions
        from rest_automation.case_context import RestContext
        config = load_config()
        available = populated_regions(config)
        if region_name:
            matches = [name for name in available if name.casefold() == region_name.casefold()]
            if not matches:
                logger.error("No credential pair configured for region %s", region_name)
                raise SystemExit(f"No configured credential pair for region {region_name!r}.")
            available = matches
        else:
            missing = [name for name in config["endpoints"] if name not in available]
            if missing:
                names = ", ".join(missing)
                if require_all_regions:
                    message = f"Missing access key or secret key in config/region_credentials.json for {names}."
                    logger.error(message)
                    raise SystemExit(message)
                logger.warning("Skipping regions without a credential pair | %s", names)
        inputs = json.loads((ROOT/"testdata/rest_cases.json").read_text(encoding="utf-8-sig"))
        for region in available or [None]:
            logger.info("Region %s | starting %d selected REST cases", region or "Unconfigured", len(rest))
            for fn in enter_modules(logger, rest, region):
                case_inputs=inputs.get(fn.tc_id,{})
                regional=case_inputs.get("regions",{}).get(region,case_inputs)
                variants=regional.get("variants",[regional])
                if not isinstance(variants,list) or not variants:
                    raise ValueError(fn.tc_id+" requires at least one variant")
                for index,variant in enumerate(variants,1):
                    ctx = RestContext(region,fn.tc_id,config,{fn.tc_id:variant})
                    result = log_case(logger, fn, ctx, index if len(variants) > 1 else None)
                    if len(variants)>1:
                        result["case_summary"]+=f" [{variant.get('label',index)}]"
                    rows.append(result)
                    with trace_path.open("a", encoding="utf-8") as trace:
                        trace.write(json.dumps(dict(result,requests=ctx.exchanges))+"\n")
                    if ctx._client is not None:
                        ctx._client.close()
    if ui:
        from ui_automation.case_context import UiContext
        inputs = json.loads((ROOT/"testdata/ui_cases.json").read_text(encoding="utf-8-sig"))
        for fn in enter_modules(logger, ui, "UI"):
            rows.append(log_case(logger, fn, UiContext(fn.tc_id, inputs)))
    report_path = report(rows, run_id=run_id)
    counts = {status: sum(row["result"] == status for row in rows)
              for status in ("PASS", "FAIL", "BLOCKED")}
    logger.info("Run complete total=%d pass=%d fail=%d blocked=%d", len(rows),
                counts["PASS"], counts["FAIL"], counts["BLOCKED"])
    if email is not False:
        try:
            if send_report(report_path, automatic=email is None):
                logger.info("Report email accepted | run=%s", run_id)
        except (OSError, ValueError, ImportError) as exc:
            logger.error("Report email failed | run=%s | %s", run_id, exc)
    return 1 if any(r["result"]=="FAIL" for r in rows) else 2 if any(r["result"]=="BLOCKED" for r in rows) else 0
