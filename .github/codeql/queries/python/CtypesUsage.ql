/**
 * @name Plugin use of ctypes
 * @description Native ctypes access can execute outside Dispatcharr's plugin-local wrappers.
 * @kind problem
 * @problem.severity warning
 * @precision high
 * @id plugin/sandbox-bypass/ctypes-usage
 * @tags security external/cwe/cwe-693
 */

import python
import ChildProcessContext

/** Importing only the library-discovery helper does not load native code. */
predicate isFindLibraryImport(Import imp) {
  exists(ImportMember member |
    member = imp.getAName().getValue() and
    member.getModule().(ImportExpr).getImportedModuleName() = "ctypes.util" and
    member.getName() = "find_library"
  ) and
  not exists(ImportMember member |
    member = imp.getAName().getValue() and
    (
      member.getModule().(ImportExpr).getImportedModuleName() != "ctypes.util" or
      member.getName() != "find_library"
    )
  ) and
  not exists(ImportExpr expr | expr = imp.getAName().getValue())
}

from Import imp
where
  imp.getAnImportedModuleName() = "ctypes" and
  not isFindLibraryImport(imp) and
  not childOnlyModule(imp.getEnclosingModule())
select imp, "ctypes can load native code outside Dispatcharr's plugin capability wrappers."
