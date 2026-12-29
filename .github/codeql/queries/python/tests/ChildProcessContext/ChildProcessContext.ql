import python
import ChildProcessContext

from Module m
where childOnlyModule(m) and m.getLocation().getFile().getRelativePath().matches("%.py")
select m, "Child-only module"
