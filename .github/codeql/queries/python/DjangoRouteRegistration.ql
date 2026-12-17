/**
 * @name Plugin modification of Django URL routes
 * @description Modifying Django's active URL resolver is not a supported Dispatcharr plugin API.
 * @kind problem
 * @problem.severity warning
 * @precision medium
 * @id plugin/unsupported-api/django-route-registration
 * @tags reliability
 */

import python
import semmle.python.ApiGraphs
import semmle.python.dataflow.new.DataFlow

/** URL patterns obtained from Django's active resolver, including local aliases. */
predicate activePatterns(Expr expression) {
  exists(Expr source |
    (
      source = API::moduleImport("django").getMember("urls").getMember("get_resolver")
          .getACall().getReturn().getMember("url_patterns").asSource().asExpr()
      or
      source = API::moduleImport("django").getMember("urls").getMember("get_resolver")
          .getACall().getReturn().getMember("urlconf_module")
          .getMember("urlpatterns").asSource().asExpr()
      or
      source = API::moduleImport("django").getMember("urls").getMember("resolvers")
          .getMember("get_resolver").getACall().getReturn()
          .getMember("url_patterns").asSource().asExpr()
      or
      source = API::moduleImport("dispatcharr").getMember("urls")
          .getMember("urlpatterns").asSource().asExpr()
      or
      source = API::moduleImport("apps").getAMember().getMember(["urls", "api_urls"])
          .getMember("urlpatterns").asSource().asExpr()
    ) and
    DataFlow::localFlow(DataFlow::exprNode(source), DataFlow::exprNode(expression))
  )
}

/** The root URL module or active resolver, including local aliases. */
predicate activeRouteOwner(Expr expression, string attribute) {
  exists(Expr source |
    (
      attribute = "urlpatterns" and
      source = API::moduleImport("dispatcharr").getMember("urls").asSource().asExpr()
      or
      attribute = "urlpatterns" and
      source = API::moduleImport("apps").getAMember().getMember(["urls", "api_urls"])
          .asSource().asExpr()
      or
      attribute = "url_patterns" and
      source = API::moduleImport("django").getMember("urls").getMember("get_resolver")
          .getACall().getReturn().asSource().asExpr()
    ) and
    DataFlow::localFlow(DataFlow::exprNode(source), DataFlow::exprNode(expression))
  )
}

from AstNode candidate
where
  exists(Call call, Attribute method |
    call.getFunc() = method and
    method.getName() in ["append", "extend", "insert"] and
    activePatterns(method.getObject()) and
    candidate = call
  )
  or
  exists(AssignStmt assignment, Subscript target |
    assignment.getATarget() = target and activePatterns(target.getObject()) and
    candidate = target
  )
  or
  exists(AssignStmt assignment, Attribute target |
    assignment.getATarget() = target and
    activeRouteOwner(target.getObject(), target.getName()) and
    candidate = target
  )
  or
  exists(AugAssign assignment |
    activePatterns(assignment.getTarget()) and candidate = assignment.getTarget()
  )
  or
  exists(AssignStmt assignment, Attribute target, For loop, Name variable, Name receiver |
    assignment.getATarget() = target and target.getName() = "callback" and
    target.getObject() = receiver and loop.getTarget() = variable and
    receiver.getId() = variable.getId() and receiver.getScope() = variable.getScope() and
    loop.contains(assignment) and activePatterns(loop.getIter()) and
    candidate = target
  )
select candidate, "Modifying Django's active URL resolver is not a supported plugin API."
