# NHL Tonight

Companion plugin for **NHL Tonight**, a broadcast-style NHL info channel (live scores, matchups, goalies,
standings, goal alerts, music) that runs as its own Docker container and streams MPEG-TS.

**This plugin requires the NHL Tonight container** — install it first:
https://github.com/mstanka11/nhl-tonight

The plugin:
- creates (or adopts) the channel, the custom stream and the XMLTV EPG source, and links the guide;
- makes Dispatcharr the place to configure the channel (theme, music, goal alerts, on-demand, …) and keeps
  the container in sync, including channel numbers of your Teamarr event channels;
- adds buttons for status, refresh, skip track and restart.

Requires Dispatcharr 0.34.0+. Capabilities: `outbound_network`, `persistent_service`.
