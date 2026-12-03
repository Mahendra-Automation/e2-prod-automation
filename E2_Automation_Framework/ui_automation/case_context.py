from case_runtime import Blocked, ROOT
import json

class UiContext:
    def __init__(self, case_id, inputs):
        self.region = "console"
        self.case_id = case_id
        self.inputs = inputs.get(case_id, {})
        self.code, self.message = "", ""

    def workflow(self):
        if not self.inputs.get("base_url"):
            raise Blocked("Supply base_url for " + self.case_id)
        from .browser import run_steps
        settings = self.inputs
        steps = settings.get("steps")
        if not steps:
            patterns = json.loads((ROOT/"ui_automation/bucket_workflows.json").read_text())
            steps = []
            for token in patterns[self.case_id].split():
                action, selector = token.split(":")
                step = {"action":action,"selector":selector}
                try:
                    if action in ("select","fill"):
                        step["value"] = settings["values"][selector]
                    elif action == "text":
                        step["expected"] = settings["expected"][selector]
                    elif action == "submit":
                        step.update(settings["responses"][selector],action="response")
                    elif action == "upload":
                        step.update(filename={"primary":"upload_primary.bin","replacement":"upload_replacement.bin","empty":"upload_empty.bin"}[selector])
                except KeyError as exc:
                    raise Blocked(f"Supply {self.case_id} input for {selector}: {exc}") from exc
                steps.append(step)
            if self.case_id in {"TC253","TC255","TC256","TC257","TC258","TC259","TC260","TC262","TC263","TC265","TC267","TC268","TC269","TC270","TC272","TC274","TC275","TC276","TC277","TC278","TC279","TC280","TC281","TC282","TC283","TC284","TC286","TC287","TC288","TC289","TC290","TC294","TC295","TC296","TC298","TC299","TC300"}:
                if not settings.get("verification_steps"):
                    raise Blocked(self.case_id + " requires the remaining acceptance checks in verification_steps or a complete steps override")
                steps.extend(settings["verification_steps"])
        selectors = json.loads((ROOT/"ui_automation/config/selectors.json").read_text())
        missing = {s["selector"] for s in steps if "selector" in s and s["selector"] not in selectors}
        if missing:
            raise Blocked("Supply selectors: " + ", ".join(sorted(missing)))
        self.code, self.message = run_steps(settings["base_url"],steps,selectors)
