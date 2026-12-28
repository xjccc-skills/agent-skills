"""Render one answer in a disposable, time-limited Chrome process."""
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

from page_checks import VIEWPORTS, measure, read_view

ORIGIN = "https://design.invalid/"
# Let local submit handlers run. Native submissions still cannot send form data.
POLICY = ("sandbox allow-scripts allow-forms; default-src 'none'; base-uri 'none'; form-action 'none'; "
          "style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; font-src data:")
SIZES = ("narrow", "wide")


def document(raw):
    """Accept one standalone document, optionally wrapped in a single Markdown fence."""
    text = raw.strip()
    fenced = re.fullmatch(r"```(?:html)?\s*\n(.*)\n```", text, flags=re.S | re.I)
    if fenced:
        text = fenced[1].strip()
    if (not re.fullmatch(r"(?:<!doctype\s+html>\s*)?<html\b.*</html\s*>", text, re.S | re.I)
            or len(re.findall(r"<html\b", text, re.I)) != 1):
        return None
    return text


def format_issue(raw):
    """Describe rejected output without extracting, repairing or exposing answer text."""
    if not raw.strip():
        return "空答卷"
    if len(re.findall(r"<html\b", raw, re.I)) > 1:
        return "检测到多个 HTML 起始标记"
    if not re.search(r"<html\b", raw, re.I):
        return "缺少 HTML 起始标记"
    if not re.search(r"</html\s*>", raw, re.I):
        return "缺少 HTML 结束标记"
    return "HTML 外有附加内容或文档边界不合规"


def capture(browser, html, case, size, path, inspect):
    width, height = VIEWPORTS[case][SIZES.index(size)]
    context = browser.new_context(viewport={"width": width, "height": height}, locale="zh-CN",
                                  offline=True, service_workers="block", accept_downloads=False,
                                  reduced_motion="reduce", timezone_id="Asia/Shanghai")
    page = context.new_page()
    page.set_default_timeout(850)
    blocked = []
    served = False

    def route_request(route):
        nonlocal served
        request = route.request
        if (not served and request.url == ORIGIN and request.is_navigation_request()
                and request.frame == page.main_frame):
            served = True
            route.fulfill(status=200, headers={"Content-Security-Policy": POLICY,
                          "Content-Type": "text/html; charset=utf-8"}, body=html)
        else:
            blocked.append("request")
            route.abort()

    context.route("**/*", route_request)
    context.route_web_socket("**/*", lambda socket: socket.close())
    context.on("page", lambda other: other.close())
    page.on("dialog", lambda dialog: dialog.dismiss())
    page.on("console", lambda event: blocked.append("policy") if event.text == "offline-violation" else None)
    page.add_init_script("""addEventListener('securitypolicyviolation', () => console.warn('offline-violation'))""")
    try:
        page.goto(ORIGIN, wait_until="load", timeout=5000)
        page.screenshot(path=path, animations="disabled", timeout=5000)
        result = inspect(page) if not blocked else None
        if blocked or page.url.split("#")[0] != ORIGIN:
            raise ValueError("违反离线页面约束")
        return result
    finally:
        context.close()


def worker(channel, case):
    from playwright.sync_api import Error, sync_playwright

    html = sys.stdin.buffer.read().decode("utf-8")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel=channel, chromium_sandbox=True, headless=True,
            args=["--disable-background-networking", "--disable-extensions",
                  "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"],
        )
        try:
            # Each screenshot starts from an independent initial page, before any interactions.
            diagnostics = []
            wide = capture(browser, html, case, "wide", Path("wide.png"), read_view)
            checks = capture(browser, html, case, "narrow", Path("narrow.png"),
                             lambda page: measure(page, case, wide, diagnostics))
            return dict(version=browser.version, checks=checks, diagnostics=diagnostics)
        except ValueError:
            return dict(version=browser.version, invalid="违反离线页面约束")
        except Error:
            return dict(version=browser.version, error="浏览器未完成本卷，缺少渲染证据")
        finally:
            browser.close()


def _invoke(channel, case, html, directory):
    allowed = ("PATH", "LANG", "SYSTEMROOT", "WINDIR", "LOCALAPPDATA", "PROGRAMFILES",
               "PROGRAMFILES(X86)", "PLAYWRIGHT_BROWSERS_PATH", "XDG_CACHE_HOME", "HOME")
    env = {name: os.environ[name] for name in allowed if name in os.environ}
    args = [sys.executable, "-B", str(Path(__file__).resolve()), channel, case]
    with subprocess.Popen(args, cwd=directory, env=env, start_new_session=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        try:
            data, _ = child.communicate(html.encode(), timeout=45)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            if os.name == "posix":
                os.killpg(child.pid, signal.SIGKILL)
            else:
                child.kill()
            raise
    if child.returncode:
        raise RuntimeError("浏览器启动或检查失败，请核对 Playwright、Chrome 和系统沙箱")
    return json.loads(data)


def render(channel, case, html, out=None, key=None):
    with tempfile.TemporaryDirectory(prefix="design-page-") as directory:
        result = _invoke(channel, case, html, directory)
        if "checks" in result:
            checks = result["checks"]
            if len(checks) != 10 or not all(type(value) is bool for value in checks.values()):
                raise RuntimeError("本卷缺少检查结果")
            result["screenshots"] = []
            if out is not None:
                for size in SIZES:
                    path = f"shots/{key}-{size}.png"
                    (out / path).write_bytes((Path(directory) / f"{size}.png").read_bytes())
                    result["screenshots"].append(path)
        return result


if __name__ == "__main__":
    print(json.dumps(worker(sys.argv[1], sys.argv[2])))
