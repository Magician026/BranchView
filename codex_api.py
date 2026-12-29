"""Small, conservative bridge to the local Codex app-server.

The bridge deliberately talks to ``codex app-server`` over stdio instead of
editing Codex's SQLite files.  ``rename`` reads the name immediately before
writing it and reads it once more afterwards.  This makes an automatic title
update fail safely when the user has renamed the thread in the meantime.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import time
from typing import Any
from urllib.parse import quote


DEFAULT_TIMEOUT = 8.0


class CodexApiError(RuntimeError):
    """Base error for failures talking to the local Codex app-server."""


class CodexUnavailable(CodexApiError):
    """The local ``codex`` executable or app-server could not be started."""


class CodexRpcError(CodexApiError):
    """The app-server returned a JSON-RPC error."""


class TitleChanged(CodexApiError):
    """The thread changed after it was read and before this update."""

    def __init__(self, thread_id: str, expected: str, actual: str | None):
        self.thread_id = thread_id
        self.expected = expected
        self.actual = actual
        shown = "(untitled)" if actual is None else repr(actual)
        super().__init__(
            f"thread {thread_id} name changed while updating: "
            f"expected {expected!r}, found {shown}"
        )


class RenameVerificationError(CodexApiError):
    """Codex acknowledged a rename but its subsequent read disagreed."""


class ForkVerificationError(CodexApiError):
    """Codex created a fork whose metadata could not be verified."""


def thread_url(thread_id: str) -> str:
    """Return the deep link understood by the Codex desktop app."""

    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string")
    # UUIDs are the normal case.  Quote the fallback as a precaution for IDs
    # from future app-server versions.
    return "codex://threads/" + quote(thread_id.strip(), safe="-._~")


def _codex_executable() -> str:
    # Tests and packaged launchers can provide an explicit executable.  Normal
    # desktop installs expose ``codex`` on PATH, while a freshly launched GUI
    # app may not have inherited that PATH.
    explicit = os.environ.get("BRANCHVIEW_CODEX_EXECUTABLE")
    if explicit:
        return explicit
    found = shutil.which("codex")
    if found:
        return found
    bundled = Path(
        "/Applications/ChatGPT.app/Contents/Resources/codex-cli/"
        "CodexCLI.app/Contents/MacOS/codex"
    )
    for candidate in (bundled, Path("/Applications/Codex.app/Contents/Resources/codex"),
                      Path.home()/".local/bin/codex", Path("/opt/homebrew/bin/codex"),
                      Path("/usr/local/bin/codex")):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    raise CodexUnavailable("找不到 Codex 可执行文件，请确认 Codex 已安装")


def _home(home: Path | None) -> Path:
    return Path(home).expanduser() if home is not None else Path.home() / ".codex"


def _read_response(
    process: subprocess.Popen[bytes],
    selector: selectors.BaseSelector,
    request_id: int,
    deadline: float,
) -> dict[str, Any]:
    """Read lines until the response for ``request_id`` arrives."""

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise CodexApiError("Codex app-server 请求超时")
        events = selector.select(remaining)
        if not events:
            raise CodexApiError("Codex app-server 请求超时")
        line = process.stdout.readline() if process.stdout else b""
        if not line:
            detail = ""
            if process.poll() is not None:
                detail = f"（进程退出码 {process.returncode}）"
            raise CodexUnavailable("Codex app-server 提前退出" + detail)
        try:
            message = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if message.get("id") != request_id:
            continue
        if "error" in message:
            error = message["error"]
            if isinstance(error, dict):
                text = error.get("message") or repr(error)
            else:
                text = repr(error)
            raise CodexRpcError(str(text))
        return message


class _AppServer:
    """One initialized stdio session, reused for a read/set/read operation."""

    def __init__(self, home: Path | None, timeout: float):
        self.home = _home(home)
        self.timeout = timeout
        self.process: subprocess.Popen[bytes] | None = None
        self.selector: selectors.BaseSelector | None = None
        self.deadline = 0.0
        self.request_id = 0

    def __enter__(self) -> "_AppServer":
        environment = os.environ.copy()
        environment["CODEX_HOME"] = str(self.home)
        try:
            # Unbuffered stdout matters here.  A BufferedReader may prefetch a
            # notification and the next response, making selector readiness
            # checks unreliable on the following call.
            self.process = subprocess.Popen(
                [_codex_executable(), "app-server", "--listen", "stdio://"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=environment,
                bufsize=0,
            )
        except OSError as exc:
            raise CodexUnavailable(f"无法启动 Codex app-server: {exc}") from exc
        if self.process.stdout is None or self.process.stdin is None:
            raise CodexUnavailable("Codex app-server 未提供 stdio 通道")
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)
        self.deadline = time.monotonic() + self.timeout
        try:
            self.call("initialize", {
                "clientInfo": {"name": "BranchView", "version": "0.1"},
                "capabilities": {"experimentalApi": True},
            })
            self.process.stdin.write(b'{"jsonrpc":"2.0","method":"initialized","params":{}}\n')
            self.process.stdin.flush()
            return self
        except Exception:
            self.__exit__(None, None, None)
            raise

    def call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        if self.process is None or self.process.stdin is None or self.selector is None:
            raise CodexUnavailable("Codex app-server 会话尚未启动")
        self.request_id += 1
        packet = json.dumps(
            {"jsonrpc": "2.0", "id": self.request_id, "method": method, "params": params},
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8") + b"\n"
        try:
            self.process.stdin.write(packet)
            self.process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise CodexUnavailable("无法写入 Codex app-server") from exc
        return _read_response(self.process, self.selector, self.request_id, self.deadline)

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self.selector is not None:
            self.selector.close()
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=0.5)
        if self.process:
            for stream in (self.process.stdin, self.process.stdout):
                if stream:
                    stream.close()


def _rpc(
    method: str,
    params: dict[str, Any],
    *,
    home: Path | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Perform one app-server request in a short-lived, isolated process."""

    if timeout <= 0:
        raise ValueError("timeout must be positive")
    with _AppServer(home, timeout) as server:
        # The caller may pass a non-standard method in tests.  Production
        # callers use this for one inexpensive request only.
        return server.call(method, params)


def _thread_from_response(response: dict[str, Any]) -> dict[str, Any]:
    result = response.get("result")
    thread = result.get("thread") if isinstance(result, dict) else None
    if not isinstance(thread, dict):
        raise CodexApiError("Codex app-server 返回的线程数据无效")
    return thread


def _thread_name(thread: dict[str, Any]) -> str | None:
    value = thread.get("name")
    if value is None:
        return None
    return str(value)


def _thread_id(thread: dict[str, Any]) -> str:
    value = thread.get("id")
    if not isinstance(value, str) or not value.strip():
        raise ForkVerificationError("Codex 返回的分支没有有效 ID")
    return value.strip()


def _project_id(thread: dict[str, Any]) -> str:
    value = thread.get("projectId")
    return value.strip() if isinstance(value, str) else ""


def _safe_fork_warning(kind: str) -> str:
    """Keep app-server details out of user-facing toasts and logs."""
    return {
        "source": "分支已创建，但来源暂未核对，请刷新后核查。",
        "title": "分支已创建，但标题未确认，请刷新后核查。",
        "project": "分支已创建，但项目归属未确认，请刷新后核查。",
    }[kind]


def fork_thread(
    thread_id: str,
    default_name: str,
    project_id: str = "",
    *,
    home: Path | None = None,
    last_turn_id: str | None = None,
) -> dict[str, Any]:
    """Create one persistent fork, optionally ending at a completed turn.

    The app-server owns fork creation and project inheritance.  This function
    performs one fork request only, so a timeout is surfaced instead of being
    retried into a second real conversation.  The returned ID remains useful
    when a later, best-effort title or project update cannot be confirmed.
    """
    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string")
    if not isinstance(default_name, str) or not default_name.strip():
        raise ValueError("default_name must not be empty")
    if not isinstance(project_id, str):
        raise TypeError("project_id must be a string")
    source_id = thread_id.strip()
    if last_turn_id is not None and (not isinstance(last_turn_id, str) or not last_turn_id.strip()):
        raise ValueError("请选择有效的对话轮次。")
    requested_name = default_name.strip()
    requested_project = project_id.strip()
    warning = ""
    numbered = False

    with _AppServer(home, 18.0) as server:
        source = _thread_from_response(
            server.call("thread/read", {"threadId": source_id, "includeTurns": False})
        )
        if _thread_id(source) != source_id:
            raise ForkVerificationError("Codex 返回的源会话与所选会话不一致，请刷新后重试")
        source_project = _project_id(source)
        params = {
            "threadId": source_id,
            "deferGoalContinuation": True,
            "ephemeral": False,
            "excludeTurns": True,
            "attachToSource": False,
        }
        if last_turn_id is not None:
            # Never retry a rejected historic fork at the end of the thread.
            params["lastTurnId"] = last_turn_id
        fork_response = server.call("thread/fork", params)
        child = _thread_from_response(fork_response)
        child_id = _thread_id(child)
        if child_id == source_id:
            raise ForkVerificationError("Codex 返回的分支 ID 与源会话相同，请刷新后核查")
        fork_parent = child.get("forkedFromId")
        if fork_parent is not None and fork_parent != source_id:
            raise ForkVerificationError("分支来源与所选会话不一致，请刷新后核查")
        try:
            verification_response = server.call(
                "thread/read", {"threadId": child_id, "includeTurns": False}
            )
        except CodexApiError:
            # A just-created thread can lag one projection read. The fork
            # response itself is sufficient only when it already carries the
            # exact source relation.
            if fork_parent != source_id:
                raise ForkVerificationError("Codex 未确认新分支来源，请刷新后核查")
            warning = _safe_fork_warning("source")
        else:
            verified = _thread_from_response(verification_response)
            if _thread_id(verified) != child_id:
                raise ForkVerificationError("Codex 返回的分支 ID 与新会话不一致，请刷新后核查")
            if verified.get("forkedFromId") != source_id:
                raise ForkVerificationError("Codex 返回的分支来源与所选会话不一致")
            child = verified

        current_name = _thread_name(child)
        inherited_names = {name for name in (_thread_name(source),) if name}
        if current_name in (None, "") or current_name in inherited_names:
            try:
                server.call("thread/name/set", {"threadId": child_id, "name": requested_name})
                named = _thread_from_response(
                    server.call("thread/read", {"threadId": child_id, "includeTurns": False})
                )
                if _thread_name(named) != requested_name:
                    raise ForkVerificationError("Codex 未确认新分支标题")
                numbered = True
            except (CodexApiError, ValueError):
                warning = warning or _safe_fork_warning("title")
        elif current_name != requested_name:
            warning = warning or "分支已创建，Codex 已有自定义标题，已保留原标题。"

        # A fork normally inherits its source project's canonical ID.  Older
        # app-server projections can leave it blank, so fill it only when the
        # caller supplied a known local project ID and verify the write.
        child_project = _project_id(child)
        if source_project and child_project and child_project != source_project:
            warning = warning or "分支已创建，但项目归属与源会话不同，已保留 Codex 的归属。"
        project_to_assign = source_project or requested_project
        if project_to_assign and not child_project:
            try:
                server.call("thread/metadata/update", {
                    "threadId": child_id, "projectId": project_to_assign,
                })
                assigned = _thread_from_response(
                    server.call("thread/read", {"threadId": child_id, "includeTurns": False})
                )
                if _project_id(assigned) != project_to_assign:
                    raise ForkVerificationError("Codex 未确认项目归属")
            except (CodexApiError, ValueError):
                warning = warning or _safe_fork_warning("project")
    return {"id": child_id, "numbered": numbered, "warning": warning}


def rename(
    thread_id: str,
    expected: str,
    new_title: str,
    *,
    home: Path | None = None,
) -> str:
    """Rename a Codex thread after an optimistic concurrency check.

    ``expected`` is the current user-visible ``Thread.name`` value.  An
    untitled thread uses ``""`` as its public value, matching BranchView's
    reader model.  ``new_title`` is returned after a second server read.
    """

    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string")
    if not isinstance(expected, str) or not isinstance(new_title, str):
        raise TypeError("expected and new_title must be strings")
    if not new_title.strip():
        raise ValueError("new_title must not be empty")

    with _AppServer(home, DEFAULT_TIMEOUT) as server:
        before = _thread_from_response(
            server.call("thread/read", {"threadId": thread_id.strip(), "includeTurns": False})
        )
        actual = _thread_name(before)
        expected_server = expected or None
        if actual != expected_server:
            raise TitleChanged(thread_id, expected, actual)
        server.call(
            "thread/name/set",
            {"threadId": thread_id.strip(), "name": new_title.strip()},
        )
        after = _thread_from_response(
            server.call("thread/read", {"threadId": thread_id.strip(), "includeTurns": False})
        )
    actual_after = _thread_name(after)
    if actual_after != new_title.strip():
        raise RenameVerificationError(
            f"Codex 未确认线程标题已更新，期望 {new_title.strip()!r}，实际 {actual_after!r}"
        )
    return actual_after


__all__ = [
    "CodexApiError",
    "CodexRpcError",
    "CodexUnavailable",
    "RenameVerificationError",
    "TitleChanged",
    "rename",
    "thread_url",
]
