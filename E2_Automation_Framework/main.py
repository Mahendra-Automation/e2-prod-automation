#"""Select REST modules in TESTS_TO_RUN and individual cases in each module.""" 
import argparse
import re
from rest_automation.testcases import CASES as REST
from ui_automation.testcases import CASES as UI

# "buckets" runs its CASES list. "buckets[tc019_create_dated_regional_bucket]"
# runs only that function. To run just one case, leave only that selector here.
TESTS_TO_RUN = [
    "authentication",
    "permissions",
    "buckets",
    "objects",
    "object_keys",
    "conditional_writes",
    "ranges",
    "copy",
    "deletion",
    "listing",
    "object_tags",
    "multipart",
    "versioning",
    "object_lock",
    "retention",
    "cors",
    "encryption",
    "lifecycle",
    "policy_tags",
    "integrations",
    "select_content",
]

def selected(registry, selection, parser):
    selectors = registry if selection is None else selection
    cases = []
    for selector in selectors:
        match = re.fullmatch(r"([a-zA-Z_][a-zA-Z0-9_]*)(?:\[\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\])?",
                             selector.strip())
        if not match:
            parser.error(f"Invalid selector {selector!r}. Use module or module[function_name].")
        module, function = match.groups()
        if module not in registry:
            parser.error(f"Unknown module {module!r}. See --list-modules.")
        module_cases = registry[module]
        if function is None:
            cases.extend(module_cases)
            continue
        matches = [case for case in module_cases if case.__name__ == function]
        if not matches:
            parser.error(f"{function!r} is not in the enabled CASES list for {module!r}.")
        cases.extend(matches)
    return list(dict.fromkeys(cases))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for suite in ("rest", "ui"):
        parser.add_argument("--" + suite, action="store_true")
        parser.add_argument("--" + suite + "-modules", metavar="SELECTOR[,SELECTOR...]",
                            help="Select modules or individual cases with module[function_name]")
    parser.add_argument("--list-modules", action="store_true")
    parser.add_argument("--list-cases", action="store_true")
    region_selection = parser.add_mutually_exclusive_group()
    region_selection.add_argument("--region", help="Run REST cases only in this region")
    region_selection.add_argument("--all-regions", action="store_true",
                                  help="Require credentials for every configured E2 region")
    parser.add_argument("--list-regions", action="store_true",
                        help="Show regional credential readiness without making API calls")
    mail = parser.add_mutually_exclusive_group()
    mail.add_argument("--email", action=argparse.BooleanOptionalAction,
                      help="Override automatic email configured in config/report_email.json")
    mail.add_argument("--email-report", metavar="RUN_ID",
                      help="Email a saved consolidated report without running tests")
    mail.add_argument("--authorize-gmail", action="store_true",
                      help="Authorize the configured Gmail sender once in a browser")
    args = parser.parse_args()

    if args.list_regions:
        if any((args.rest, args.ui, args.rest_modules, args.ui_modules, args.region, args.all_regions,
                args.list_modules, args.list_cases, args.email_report, args.authorize_gmail,
                args.email is not None)):
            parser.error("--list-regions is a standalone command")
        from rest_automation.config import load_config, populated_regions
        config = load_config()
        ready = set(populated_regions(config))
        for name in config["endpoints"]:
            status = "credentials present" if name in ready else "missing access key or secret key"
            print(f"{name} ({config['region_codes'][name]}) | {status}")
        print(f"{len(ready)} of {len(config['endpoints'])} regional credential pairs present.")
        return 0

    if args.authorize_gmail:
        import json
        from case_runtime import ROOT
        from gmail_oauth import authorize
        if any((args.rest, args.ui, args.rest_modules, args.ui_modules, args.region,
                args.all_regions, args.list_modules, args.list_cases)):
            parser.error("--authorize-gmail cannot be combined with test selection")
        try:
            settings = json.loads((ROOT / "config/report_email.json").read_text(encoding="utf-8-sig"))
            if not settings.get("sender"):
                raise ValueError("Set sender in config/report_email.json.")
            authorize(ROOT, settings["sender"], settings.get("gmail_oauth_client_id"))
        except (OSError, ValueError, ImportError) as exc:
            print(f"Gmail authorization failed: {exc}")
            return 3
        print("Gmail sender authorized for the configured account.")
        return 0

    if args.email_report:
        if any((args.rest, args.ui, args.rest_modules, args.ui_modules, args.region,
                args.all_regions, args.list_modules, args.list_cases)):
            parser.error("--email-report cannot be combined with test selection")
        if not re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{8}", args.email_report):
            parser.error("--email-report expects a run ID such as 20261126-160849-0a05d923")
        from case_runtime import ROOT, send_report
        path = ROOT / "reports/consolidated" / f"{args.email_report}.csv"
        try:
            send_report(path)
        except (OSError, ValueError, ImportError) as exc:
            print(f"Report email failed: {exc}")
            return 3
        print(f"Report email accepted for run {args.email_report}")
        return 0

    if args.list_modules:
        print("REST", ", ".join(REST))
        print("UI", ", ".join(UI))
        return 0
    if (args.rest_modules and not args.rest) or (args.ui_modules and not args.ui):
        parser.error("Module selection requires the corresponding suite flag")

    if args.rest or args.ui:
        rest_names = args.rest_modules.split(",") if args.rest_modules else None
        ui_names = args.ui_modules.split(",") if args.ui_modules else None
        rest = selected(REST, rest_names, parser) if args.rest else []
        ui = selected(UI, ui_names, parser) if args.ui else []
    else:
        if not TESTS_TO_RUN:
            parser.error("Add REST module names to TESTS_TO_RUN in main.py. See --list-modules.")
        rest = selected(REST, TESTS_TO_RUN, parser)
        ui = []

    if not (rest or ui):
        print("No cases selected. Check the CASES lists in the selected modules.")
        return 0
    if (args.region or args.all_regions) and not rest:
        parser.error("Region selection requires selected REST cases")
    if args.list_cases:
        for case in rest + ui:
            print(case.tc_id, f"{case.__module__.rsplit('.', 1)[-1]}[{case.__name__}]", case.__doc__)
        return 0

    from suite_execution import execute
    return execute(rest, ui, args.email, region_name=args.region, require_all_regions=args.all_regions)

if __name__ == "__main__":
    raise SystemExit(main())
