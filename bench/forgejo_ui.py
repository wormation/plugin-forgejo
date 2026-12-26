"""Check the installed pull request picker with synthetic data on this bench."""

import argparse
import hashlib
import json
from pathlib import Path

from forgejo import PROJECT, Suite, api, require
from playwright.sync_api import expect, sync_playwright

import bench


def create_draft(page, suite, calls):
    """Build a read from the palette with both package versions installed."""
    before = len(calls)
    page.goto(bench.URL + "/flows")
    page.get_by_role("button", name="New flow", exact=True).click()
    page.get_by_role("button", name="Add a node after Start", exact=True).click()
    page.get_by_role("combobox", name="Search nodes").fill("Forgejo")
    page.get_by_role("option").filter(has_text="Forgejo · 3.0.0").click()
    page.get_by_role("combobox", name="Forgejo connection").click()
    page.get_by_role("option", name="Forgejo work").click()
    page.get_by_role("textbox", name="Owner", exact=True).fill("team")
    page.get_by_role("textbox", name="Repository", exact=True).fill("tools")
    page.get_by_role("button", name="Save draft*", exact=True).click()
    expect(page.get_by_role("button", name="Save draft", exact=True)).to_be_visible()
    flow = bench.call("FlowService/GetFlow", id=page.url.split("/")[-1])["flow"]
    step = next(
        n for n in flow["nodes"] if n["type"] == suite.kinds["forgejo.repository"]
    )
    config = json.loads(step["configJson"])
    require(
        config["credential"] == suite.creds["work"]
        and config.get("operation", "issues") == "issues"
        and config["owner"] == "team"
        and config["repository"] == "tools",
        "wrong saved repository read",
    )
    page.get_by_role("button", name="Execute", exact=True).click()
    node = page.locator(f'.vue-flow__node[data-id="{step["id"]}"]')
    expect(node.get_by_role("img", name="succeeded")).to_be_visible(timeout=30000)
    require(len(calls) == before, "implicit lookup during creation, save or run")
    print("Created and executed a v3 issue list from the palette")


def check_help(page, suite):
    """Render field help on saved drafts without running the selected writes."""
    for action, fields in (
        (
            "repoCreateBranchProtection",
            ("bodyProtectedFilePatterns", "bodyUnprotectedFilePatterns"),
        ),
        ("repoEdit", ("bodyMirrorInterval",)),
        ("issueEditIssue", ("bodyMilestone",)),
        ("issueGetLabel", ("pathId",)),
        ("userCurrentGetKey", ("pathId",)),
    ):
        flow = bench.call("FlowService/CreateFlow", name="Field help: " + action)[
            "flow"
        ]
        kind, config = suite.config(action, "work")
        form = suite.forms[suite.routes[action]["kind"]]
        descriptions = {f["name"]: f.get("description") for f in form["fields"]}
        if "payloadMode" in descriptions:
            config["payloadMode"] = "fields"
        config.pop("confirm_" + action, None)
        flow["nodes"].append(
            {"id": "step", "type": kind, "configJson": json.dumps(config)}
        )
        flow["edges"] = [{"from": flow["nodes"][0]["id"], "to": "step"}]
        bench.call(
            "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
        )
        page.goto(bench.URL + "/flows/" + flow["id"])
        page.locator(".vue-flow__node[data-id=step]").dblclick()
        for layout in ("sidebar", "expanded"):
            if layout == "expanded":
                page.locator("[data-toggle-details]").click()
            for name in fields:
                hint = page.locator("#step-" + name + "-help")
                hint.wait_for()
                hint.scroll_into_view_if_needed()
                require(
                    hint.inner_text().strip() == descriptions[name]
                    and hint.evaluate(
                        "el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight"
                    ),
                    f"{layout} missing or clipped help for {action}.{name}",
                )


def check_reopen(page, suite, calls):
    """Scoped IDs must clear after a parent edit, even across inspector mounts."""
    label = next(x for x in api(PROJECT + "/labels") if x["name"] == "design")
    flow = bench.call("FlowService/CreateFlow", name="Choose a repository label")[
        "flow"
    ]
    kind, config = suite.config("issueGetLabel", "work")
    flow["nodes"].append({"id": "step", "type": kind, "configJson": json.dumps(config)})
    flow["edges"] = [{"from": flow["nodes"][0]["id"], "to": "step"}]
    bench.call(
        "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
    )
    before = len(calls)
    page.goto(bench.URL + "/flows/" + flow["id"])
    node = page.locator(".vue-flow__node[data-id=step]")
    field = page.locator("#step-pathId")
    repository = page.locator("#step-repository")
    node.dblclick()
    page.get_by_role("button", name="Look up Record ID").click()
    page.get_by_role("button", name="design").click()
    expect(field).to_have_value(str(label["id"]))
    page.locator('[data-toggle-details] + button[aria-label="Close"]').click()
    field.wait_for(state="hidden")
    node.dblclick()
    expect(field).to_have_value(str(label["id"]))
    repository.fill("site")
    expect(field).to_have_value("")
    for manual, parent in (("42", "tools"), ("{{ $json.id }}", "site")):
        field.fill(manual)
        repository.fill(parent)
        expect(field).to_have_value(manual)
    require(len(calls) == before + 1, "unexpected scoped lookup after reopen")
    print(
        "Reopened label picker cleared the picked ID and preserved typed and mapped IDs"
    )


def check_review_comment(page, suite, calls):
    """Create a fresh pending review on the disposable service for both inspectors."""
    reviews = PROJECT + "/pulls/3/reviews"
    review = api(reviews, "reviewer", "POST", {"event": "PENDING", "body": "UI check"})
    ident = str(review["id"])
    path = reviews + "/" + ident
    try:
        note = api(
            path + "/comments",
            "reviewer",
            "POST",
            {"body": "UI note", "path": "src/guide.md", "new_position": 1},
        )
        comment = str(note["id"])
        kind, config = suite.config(
            "repoGetPullReviewComment", "reviewer", pathIndex="3", pathId=ident
        )
        flow = bench.call("FlowService/CreateFlow", name="Find a review comment")[
            "flow"
        ]
        flow["nodes"].append(
            {"id": "step", "type": kind, "configJson": json.dumps(config)}
        )
        flow["edges"] = [{"from": flow["nodes"][0]["id"], "to": "step"}]
        bench.call(
            "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
        )
        before = len(calls)
        page.goto(bench.URL + "/flows/" + flow["id"])
        node = page.locator(".vue-flow__node[data-id=step]")
        field = page.locator("#step-pathComment")
        for count in (1, 2):
            node.dblclick()
            if count == 2:
                expect(field).to_have_value(comment)
                page.locator("[data-toggle-details]").click()
            page.get_by_role("button", name="Look up Review comment ID").click()
            page.get_by_role("button", name="src/guide.md · " + comment).click()
            expect(field).to_have_value(comment)
            require(len(calls) == before + count, "unexpected review lookup")
            page.locator('[data-toggle-details] + button[aria-label="Close"]').click()
            field.wait_for(state="hidden")
            if count == 1:
                page.get_by_role("button", name="Save draft*", exact=True).click()
                expect(
                    page.get_by_role("button", name="Save draft", exact=True)
                ).to_be_visible()
                page.reload()
        require(len(calls) == before + 2, "unexpected lookup on save or reopen")
        print("Review comment file path and ID verified in both inspectors")
    finally:
        api(path, "reviewer", "DELETE")


def review_flow(suite):
    """Keep the screenshot output limited to the public pull request summary."""
    kind, config = suite.config("pullRequest", "work", number="3")
    flow = bench.call("FlowService/CreateFlow", name="Review incoming changes")["flow"]
    start = flow["nodes"][0]
    start.update(x=0, y=0)
    summary = {
        "keepOnlySet": True,
        "assignments": [
            {"name": "number", "value": "{{ $json.number }}"},
            {"name": "title", "value": "{{ $json.title }}"},
            {"name": "state", "value": "{{ $json.state }}"},
        ],
    }
    flow["nodes"].extend(
        [
            {"id": "step", "type": kind, "x": 225, "configJson": json.dumps(config)},
            {
                "id": "summary",
                "name": "Review summary",
                "type": "core.set",
                "behaviorVersion": 2,
                "x": 450,
                "configJson": json.dumps(summary),
            },
        ]
    )
    flow["edges"] = [
        {"from": start["id"], "to": "step"},
        {"from": "step", "to": "summary"},
    ]
    flow = bench.call(
        "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
    )["flow"]
    status, rows, _ = bench.execute(flow)
    require(
        status == "succeeded" and rows[0]["number"] == 3 and rows[0]["id"] != 3,
        "expected a pull request with different number and ID",
    )
    return flow["id"]


def show_summary(page):
    page.locator(".vue-flow__node[data-id=summary]").dblclick()
    page.get_by_role("button", name="Hide input", exact=True).click()
    page.get_by_role("tab", name="Output", exact=True).click()
    output = page.get_by_role("tabpanel", name="Output", exact=True)
    expect(output.get_by_title("Copy title", exact=True)).to_have_text("Add guide")
    expect(output.get_by_title("Copy number", exact=True)).to_have_text("3")
    expect(output.get_by_role("columnheader")).to_have_count(4)
    page.get_by_role("button", name="Fit View", exact=True).click()
    page.locator(".vue-flow__node[data-id=step]").hover()
    page.mouse.move(0, 0)
    page.screenshot(path=bench.STATE / "forgejo-run.png", animations="disabled")
    page.locator(".vue-flow__node[data-id=step]").dblclick()
    page.get_by_role("tab", name="Parameters", exact=True).click()
    page.get_by_role("button", name="Hide input", exact=True).click()


def check(suite, forms_only=False):
    if forms_only:
        from forgejo_forms import audit

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1600, "height": 1000})
            page.set_default_timeout(10000)
            page.goto(bench.URL)
            page.wait_for_load_state("networkidle")
            sign_in(page)
            page.locator("input[type=email]").wait_for(state="hidden")
            requests = []
            page.on(
                "request",
                lambda r: (
                    requests.append(r.url)
                    if r.url.endswith(("/LookupPluginChoices", "/StartRun"))
                    else None
                ),
            )
            audit(page, suite)
            require(not requests, "unexpected lookup or run during form review")
            browser.close()
        return
    flow_id = review_flow(suite)
    calls = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.set_default_timeout(10000)
        page.on(
            "request",
            lambda r: (
                calls.append(r.url) if r.url.endswith("/LookupPluginChoices") else None
            ),
        )
        page.goto(bench.URL + "/flows/" + flow_id)
        page.wait_for_load_state("networkidle")
        sign_in(page)
        show_summary(page)
        lookup = page.get_by_role("button", name="Look up Pull request number")
        lookup.wait_for()
        page.get_by_text("succeeded", exact=True).first.wait_for()
        require(not calls, "unexpected lookup on open")
        lookup.click()
        choice = page.get_by_role("button", name="Add guide")
        choice.wait_for()
        require(len(calls) == 1, "expected one lookup")
        page.screenshot(path=bench.STATE / "forgejo-picker.png")
        choice.click()
        page.locator("[data-toggle-details]").click()
        lookup.wait_for()
        require(len(calls) == 1, "unexpected lookup on expand")
        lookup.click()
        choice.wait_for()
        require(len(calls) == 2, "expected one lookup in the expanded inspector")
        choice.click()
        require(page.locator("#step-number").input_value() == "3", "wrong picker value")
        page.locator("#step-repository").fill("site")
        page.get_by_text(
            "Check this value against the new selection.", exact=True
        ).first.wait_for()
        require(len(calls) == 2, "unexpected lookup on parent change")
        # Discard the unsaved parent change before opening the help drafts.
        page.on("dialog", lambda dialog: dialog.accept())
        check_help(page, suite)
        require(len(calls) == 2, "unexpected lookup while inspecting field help")
        check_reopen(page, suite, calls)
        before_review = len(calls)
        check_review_comment(page, suite, calls)
        review_calls = len(calls) - before_review
        create_draft(page, suite, calls)
        browser.close()
        screenshots = {
            name: hashlib.sha256((bench.STATE / name).read_bytes()).hexdigest()
            for name in ("forgejo-picker.png", "forgejo-run.png")
        }
        (bench.STATE / "forgejo-ui.json").write_text(
            json.dumps(
                {
                    "digest": suite.digest,
                    "wormation": bench.VERSION,
                    "screenshots": screenshots,
                    "review_comment_lookups": review_calls,
                    "palette_read": "pass",
                }
            )
        )
        print("Picker, changed parent and field help passed in both inspectors")


def sign_in(page):
    page.locator("input[type=email]").fill(bench.EMAIL)
    page.locator("input[type=password]").fill(
        bench.env()["WORMATION_BOOTSTRAP_ADMIN_PASSWORD"]
    )
    page.get_by_role("button", name="Sign in").click()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--forms-only", action="store_true")
    args = parser.parse_args()
    check(Suite(args.source, args.bundle), args.forms_only)
