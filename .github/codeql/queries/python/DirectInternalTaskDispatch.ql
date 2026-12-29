/**
 * @name Direct Dispatcharr task dispatch
 * @description Direct Celery dispatch bypasses the plugin task allowlist and queue.
 * @kind problem
 * @problem.severity warning
 * @precision high
 * @id plugin/sandbox-bypass/direct-internal-task
 */

import python
import semmle.python.ApiGraphs

from API::CallNode call
where
  call =
    API::moduleImport("apps")
      .getMember(["backups", "channels", "epg", "m3u", "plugins", "proxy", "vod"])
      .getMember("tasks").getMember(_).getMember(["delay", "apply_async"]).getACall()
select call, "Direct Dispatcharr task dispatch bypasses the plugin task allowlist and queue. Use the supported dispatcher for allowlisted tasks; otherwise request maintainer review."
