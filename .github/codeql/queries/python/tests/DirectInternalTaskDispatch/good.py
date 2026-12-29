from apps.epg.tasks import refresh_epg_data
from plugin.tasks import owned_task

owned_task.delay()
context["dispatch_internal_task"]("apps.epg.tasks.refresh_epg_data")

class Other:
    def delay(self):
        pass

Other().delay()
