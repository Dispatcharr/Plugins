"""Hardcoded rollout switches for trusted pluginctl automation."""

DJANGO_ROUTE_BLOCKING = "2027-02-01"
CAPABILITY_CONTRACT_DETECTION = True
SANDBOX_BYPASS_DETECTION = True
SPLIT_MANIFEST_BASE_URLS = False
MANIFEST_DOWNLOAD_TOTALS = True

# Experimental disclosure support. Keep disabled until its long-term policy is
# decided; this may be removed entirely in a future release.
AI_ASSISTED_MANIFEST_DISCLOSURE = False
