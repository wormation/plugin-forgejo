"""Compare all Forgejo form modes with the installed editor. Never execute drafts."""

import itertools
import json

from forgejo import require

import bench


def combinations(suite):
    for op, route in suite.routes.items():
        kind = route["kind"]
        fields = suite.forms[kind]["fields"]
        modes = {
            f["name"]: [option["value"] for option in f["options"]]
            for f in fields
            if f["name"] in ("address", "payloadMode", "uploadMode")
            and op in f["showIf"]["operation"]
        }
        for values in itertools.product(*modes.values()):
            config = {
                "operation": op,
                "credential": suite.creds["work"],
                **dict(zip(modes, values, strict=True)),
            }
            if any(f["name"] == "resource" for f in fields):
                config["resource"] = route["resource"]
            visible = {
                f["name"]: f.get("description", "")
                for f in fields
                if f["name"] != "credential"
                and all(
                    config.get(key) in allowed
                    for key, allowed in f.get("showIf", {}).items()
                )
            }
            yield kind, config, visible


def audit(page, suite):
    cases = list(combinations(suite))
    seen = set()
    checked = 0
    for offset in range(0, len(cases), 24):
        batch = cases[offset : offset + 24]
        flow = bench.call(
            "FlowService/CreateFlow", name=f"Inspect fields {offset + 1}"
        )["flow"]
        start = flow["nodes"][0]["id"]
        flow["edges"] = []
        for i, (kind, config, _) in enumerate(batch):
            step = f"form{i}"
            flow["nodes"].append(
                {
                    "id": step,
                    "type": suite.kinds[kind],
                    "configJson": json.dumps(config),
                    "disabled": True,
                }
            )
            flow["edges"].append({"from": start, "to": step})
        bench.call(
            "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
        )
        page.goto(bench.URL + "/flows/" + flow["id"])
        page.locator(".vue-flow__node[data-id=form0]").wait_for()
        for i, (kind, config, expected) in enumerate(batch):
            step = f"form{i}"
            action = config["operation"]
            # Nodes can be outside the viewport. Exercise the normal editor handler.
            page.locator(f".vue-flow__node[data-id={step}]").dispatch_event("dblclick")
            for toggle in ("Expand node details", "Restore sidebar"):
                button = page.get_by_role("button", name=toggle, exact=True)
                button.wait_for()
                page.locator(f'label[for="{step}-operation"]').wait_for()
                data = page.evaluate(
                    """prefix => {
                    const labels = [...document.querySelectorAll(`label[for^="${prefix}"]`)]
                      .filter(l => l.getClientRects().length);
                    return labels.map(l => {
                        const hint = document.getElementById(l.htmlFor + '-help');
                        return [l.htmlFor.slice(prefix.length), hint?.textContent.trim() || '',
                            !!hint && (!hint.getClientRects().length ||
                              hint.scrollWidth > hint.clientWidth || hint.scrollHeight > hint.clientHeight)];
                    });
                }""",
                    step + "-",
                )
                names = [name for name, _, _ in data]
                require(
                    names == ["credential", *expected],
                    f"{action}: {toggle} field order: {names}, expected {list(expected)}",
                )
                for name, text, clipped in data[1:]:
                    require(
                        text == expected[name].strip() and not clipped,
                        f"{action}: {toggle} missing or clipped {name}",
                    )
                    seen.add((kind, name))
                checked += 1
                button.dispatch_event("click")
            page.get_by_role(
                "button", name="Expand node details", exact=True
            ).wait_for()
            page.locator(
                '[data-toggle-details] + button[aria-label="Close"]'
            ).dispatch_event("click")
            page.locator("[data-toggle-details]").wait_for(state="hidden")
        print(
            f"Inspected {offset + len(batch)}/{len(cases)} configurations", flush=True
        )
    declared = {
        (kind, f["name"])
        for kind, form in suite.forms.items()
        for f in form["fields"]
        if f["name"] != "credential"
    }
    require(seen == declared, f"unreachable fields: {sorted(declared - seen)}")
    report = {
        "digest": suite.digest,
        "wormation": bench.VERSION,
        "operations": len(suite.routes),
        "configurations": len(cases),
        "layouts": checked,
        "fields": len(seen),
    }
    (bench.STATE / "forgejo-forms.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)
