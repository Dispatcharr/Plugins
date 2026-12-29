import python
import semmle.python.ApiGraphs
import semmle.python.dataflow.new.TaintTracking

/** A plugin entry point and files within its directory. */
private predicate pluginFile(Module entry, Module file) {
  entry.getLocation().getFile().getBaseName() = "plugin.py" and
  (
    entry.getLocation().getFile().getParent().getRelativePath() = ""
    or
    file.getLocation().getFile().getRelativePath().matches(
      entry.getLocation().getFile().getParent().getRelativePath() + "/%"
    )
  )
}

private predicate importsModule(Module source, Module target, Module entry) {
  pluginFile(entry, source) and pluginFile(entry, target) and
  exists(ImportingStmt imp, string name |
    imp.getEnclosingModule() = source and
    (
      name = imp.getAnImportedModuleName()
      or
      // Dispatcharr loads plugin.py as part of a synthetic package. CodeQL
      // may not resolve its relative imports when there is no __init__.py.
      source = entry and
      exists(ImportMember member, ImportExpr relative |
        member = imp.(Import).getAName().getValue() and
        relative = member.getModule() and
        relative.getLevel() = 1 and
        (
          name = relative.getName()
          or
          name = relative.getName() + "." + member.getName()
        )
      )
    ) and
    (
      target.getName() = name or
      target.getName() = name + ".__init__" or
      exists(string prefix |
        (
          entry.getLocation().getFile().getParent().getRelativePath() = "" and prefix = ""
          or
          prefix = entry.getLocation().getFile().getParent().getRelativePath() + "/"
        ) and
        target.getLocation().getFile().getRelativePath() =
          prefix + name.regexpReplaceAll("\\.", "/") + ".py"
      )
    )
  )
}

private predicate reachable(Module source, Module target, Module entry) {
  source = target
  or
  exists(Module next |
    importsModule(source, next, entry) and
    reachable(next, target, entry)
  )
}

/** A literal python -m command reaching a subprocess call in the plugin entry point. */
private predicate pythonCommand(List command) {
  command.getElt(0).(StringLiteral).getText().regexpMatch("(^|.*/)(python[0-9.]*)(\\.exe)?$")
  or
  command.getElt(0) = API::moduleImport("sys").getMember("executable").asSource().asExpr()
  or
  exists(Call resolverCall, Attribute method, Name receiver, Function caller, Function resolver |
    resolverCall = command.getElt(0) and
    resolverCall.getFunc() = method and
    receiver = method.getObject() and receiver.getId() = "self" and
    caller = resolverCall.getScope() and
    resolver.getEnclosingScope() = caller.getEnclosingScope() and
    resolver.getName() = method.getName() and
    (
      // A simple helper returning the current interpreter.
      exists(Return ret |
        ret.getScope() = resolver and
        ret.getValue() =
          API::moduleImport("sys").getMember("executable").asSource().asExpr() and
        not exists(Return other |
          other.getScope() = resolver and other != ret
        )
      )
      or
      // A resolver that checks Python candidates and searches PATH, as used
      // by plugins running under hosts where sys.executable may be uWSGI.
      exists(StringLiteral candidate, API::CallNode lookup, Expr executable |
        candidate.getScope() = resolver and
        candidate.getText().regexpMatch("(^|.*/)(python[0-9.]*)(\\.exe)?$") and
        lookup = API::moduleImport("shutil").getMember("which").getACall() and
        lookup.asExpr().getScope() = resolver and
        executable = API::moduleImport("sys").getMember("executable").asSource().asExpr() and
        executable.getScope() = resolver and
        not exists(Return ret, StringLiteral text |
          ret.getScope() = resolver and ret.getValue() = text and
          not text.getText().regexpMatch("(^|.*/)(python[0-9.]*)(\\.exe)?$")
        )
      )
    )
  )
}

private predicate childEntry(Module entry, Module child) {
  exists(List command, API::CallNode call, string name |
    command.getEnclosingModule() = entry and
    pythonCommand(command) and
    command.getAnElt().(StringLiteral).getText() = "-m" and
    exists(int i |
      command.getElt(i).(StringLiteral).getText() = "-m" and
      name = command.getElt(i + 1).(StringLiteral).getText()
    ) and
    call = API::moduleImport("subprocess").getMember(["Popen", "run", "call", "check_call", "check_output"]).getACall() and
    not exists(call.getArgByName("shell")) and
    not exists(call.getArgByName("executable")) and
    TaintTracking::localTaint(DataFlow::exprNode(command), call.getArg(0)) and
    pluginFile(entry, child) and
    (
      entry.getLocation().getFile().getParent().getRelativePath() = "" and
      child.getLocation().getFile().getRelativePath() = name.regexpReplaceAll("\\.", "/") + ".py"
      or
      child.getLocation().getFile().getRelativePath() =
        entry.getLocation().getFile().getParent().getRelativePath() + "/" +
          name.regexpReplaceAll("\\.", "/") + ".py"
    )
  )
}

/**
 * Modules reachable from a child entry point but not through ordinary imports
 * from plugin.py. Recognized dynamic imports in the host graph retain the
 * finding. This is a static approximation, not a process isolation boundary.
 */
predicate childOnlyModule(Module target) {
  exists(Module entry, Module child |
    childEntry(entry, child) and
    reachable(child, target, entry) and
    not reachable(entry, target, entry) and
    not exists(Module host, ImportingStmt imp |
      reachable(entry, host, entry) and
      imp.getEnclosingModule() = host and
      imp.getAnImportedModuleName() = "importlib"
    ) and
    not exists(Module host, Call call, Name name |
      reachable(entry, host, entry) and
      call.getEnclosingModule() = host and
      call.getFunc() = name and
      name.getId() = ["__import__", "exec", "eval"]
    )
  )
}
