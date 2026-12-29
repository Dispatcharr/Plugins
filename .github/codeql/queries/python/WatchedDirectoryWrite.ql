/**
 * @name Direct write to a default watched directory
 * @description A write targets a known default Dispatcharr watched directory.
 * @kind problem
 * @problem.severity warning
 * @precision medium
 * @id plugin/capability-contract/watched-directory-write
 */

import python
import semmle.python.ApiGraphs
import semmle.python.dataflow.new.DataFlow

private predicate watchedLiteral(StringLiteral path) {
  path.getText().regexpMatch("^/data/(logos|m3us|epgs)(/.*)?$") and
  not path.getText().regexpMatch(".*(/\\.\\.)(/.*)?$")
}

private predicate watchedPath(DataFlow::Node node) {
  exists(StringLiteral path |
    watchedLiteral(path) and
    DataFlow::localFlow(DataFlow::exprNode(path), node)
  )
  or
  exists(AssignStmt assignment, Name target, Name use, StringLiteral path |
    assignment.getATarget() = target and
    assignment.getValue() = path and watchedLiteral(path) and
    target.getScope() instanceof Module and
    not exists(AssignStmt other, Name otherTarget |
      other != assignment and other.getATarget() = otherTarget and
      otherTarget.getVariable() = target.getVariable()
    ) and
    not exists(AugAssign change |
      change.getTarget().(Name).getVariable() = target.getVariable()
    ) and
    target.getVariable() = use.getVariable() and
    DataFlow::localFlow(DataFlow::exprNode(use), node)
  )
  or
  exists(API::CallNode join |
    join = API::moduleImport("os").getMember("path").getMember("join").getACall() and
    watchedPath(join.getArg(0)) and
    not exists(int i, DataFlow::Node arg |
      i > 0 and arg = join.getArg(i) and
      (
        not arg.asExpr() instanceof StringLiteral
        or
        arg.asExpr().(StringLiteral).getText().regexpMatch("^/.*")
        or
        arg.asExpr().(StringLiteral).getText().regexpMatch("(^|.*/)\\.\\.(/.*)?$")
      )
    ) and
    DataFlow::localFlow(join, node)
  )
}

private predicate writingMode(API::CallNode call, int position) {
  position = [0, 1] and
  exists(DataFlow::Node mode |
    (mode = call.getArg(position) or mode = call.getArgByName("mode")) and
    mode.asExpr().(StringLiteral).getText().regexpMatch(".*[wax+].*")
  )
}

from API::CallNode call
where
  call = API::builtin("open").getACall() and writingMode(call, 1) and
    (watchedPath(call.getArg(0)) or watchedPath(call.getArgByName("file")))
  or
  call = API::moduleImport("os").getMember(["mkdir", "makedirs"]).getACall() and
    (watchedPath(call.getArg(0)) or watchedPath(call.getArgByName("path")) or
      watchedPath(call.getArgByName("name")))
  or
  call = API::moduleImport("shutil").getMember(["copy", "copy2", "copyfile", "copytree", "move"]).getACall() and
    (watchedPath(call.getArg(1)) or watchedPath(call.getArgByName("dst")))
  or
  exists(API::CallNode path |
    path = API::moduleImport("pathlib").getMember("Path").getACall() and
    watchedPath(path.getArg(0)) and
    (
      call = path.getReturn().getMember(["write_text", "write_bytes", "mkdir"]).getACall()
      or
      call = path.getReturn().getMember("open").getACall() and writingMode(call, 0)
    )
  )
select call, "This write targets a default Dispatcharr watched directory. Use the host-provided directory context and declare filesystem_write where applicable."
