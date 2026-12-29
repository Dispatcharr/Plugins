from apps.epg.tasks import refresh_epg_data as refresh
import apps.m3u.tasks as m3u_tasks

refresh.delay(1)
alias = refresh
alias.apply_async(args=[1])
m3u_tasks.refresh_m3u_accounts.delay()
