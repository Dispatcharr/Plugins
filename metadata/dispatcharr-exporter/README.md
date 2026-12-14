[Back to All Plugins](../../README.md)

# Dispatcharr Exporter

**Version:** `3.4.0` | **Author:** sethwv | **Last Updated:** Nov 18 2026, 20:00 UTC

Expose Dispatcharr metrics in Prometheus exporter-compatible format for monitoring

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](https://spdx.org/licenses/MIT.html) [![Discord](https://img.shields.io/badge/Discord-Discussion-5865F2?style=flat-square&logo=discord&logoColor=white)](https://discord.com/channels/1340492560220684331/1451260201775923421) [![Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/swvn-dispatch/dispatcharr-exporter)

![Dispatcharr min](https://img.shields.io/badge/Dispatcharr_min-v0.34.0-brightgreen?style=flat-square)

## Downloads

### Latest Release

- **Download:** [`dispatcharr-exporter-latest.zip`](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.4.0/dispatcharr-exporter-3.4.0.zip)
- **Built:** Nov 18 2026, 20:00 UTC
- **Source Commit:** [`c3d4ed9`](https://github.com/Dispatcharr/Plugins/commit/c3d4ed9e9bf785af4032a09c00768b23061c4d43)

**Checksums:**
```
MD5:    5c7c046a9d4a2bbc267951bb7b62bcb8
SHA256: a38357ecd9600ddc05570262c303c882bcd904fde0ff779e74026aebd23c7075
```

### All Versions

| Version | Download | Built | Commit | MD5 | SHA256 |
|---------|----------|-------|--------|-----|--------|
| `3.4.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.4.0/dispatcharr-exporter-3.4.0.zip) | Nov 18 2026, 20:00 UTC | [`c3d4ed9`](https://github.com/Dispatcharr/Plugins/commit/c3d4ed9e9bf785af4032a09c00768b23061c4d43) | 5c7c046a9d4a2bbc267951bb7b62bcb8 | a38357ecd9600ddc05570262c303c882bcd904fde0ff779e74026aebd23c7075 |
| `3.3.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.3.0/dispatcharr-exporter-3.3.0.zip) | Nov 14 2026, 23:50 UTC | [`b81375f`](https://github.com/Dispatcharr/Plugins/commit/b81375fdec3a389032fc82bb21508f5e5b31a69b) | a12d689681878f417325e88377c18dd0 | 7bcad49556f5eed5ae4d6ff5ff1723440529edba190623259e50e8cade746668 |
| `3.2.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.2.0/dispatcharr-exporter-3.2.0.zip) | Nov 04 2026, 18:19 UTC | [`19d0128`](https://github.com/Dispatcharr/Plugins/commit/19d012811abedc11d1b81fadf135432de7dfa943) | 1668db6474d6df958bef81d101481faf | bd47c6029d109a1b745cfa56cb8c3c5aa20e0375c060fdeee589c827b174e4db |
| `3.1.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.1.0/dispatcharr-exporter-3.1.0.zip) | Jul 18 2026, 17:29 UTC | [`ddffa49`](https://github.com/Dispatcharr/Plugins/commit/ddffa49420c5dd513a9a7876998a72ce295e2242) | 1ae1da155cefd2cac233d2bf9357825a | f854184a48616b84763bdfb492496becb69dd60999fa23370eeaab7ec680264e |
| `3.0.1` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.0.1/dispatcharr-exporter-3.0.1.zip) | May 10 2026, 18:26 UTC | [`b70abd6`](https://github.com/Dispatcharr/Plugins/commit/b70abd6df9cd520bcc28ad7fced085be135897a9) | 35f2f95db36ec3a75f818f102c68ec4f | 89c83cbf9a257ad278370920451bdb9ceee5868983c8b923bd10674c7e739730 |
| `3.0.0` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.0.0/dispatcharr-exporter-3.0.0.zip) | Apr 18 2026, 19:12 UTC | [`d7eefa5`](https://github.com/Dispatcharr/Plugins/commit/d7eefa54630e8de25a980c5a894c35aa9c8e8c15) | 5b01ef6c427ee5110562934ff852e95f | 9dd77824492e890f29a491203e3fc9130e4e65da7ff95265d684c27ac9114005 |
| `2.4.2` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-2.4.2/dispatcharr-exporter-2.4.2.zip) | Mar 31 2026, 19:20 UTC | [`38c7af8`](https://github.com/Dispatcharr/Plugins/commit/38c7af86f91d7c642ceeab658d2a4689aed0fad8) | 43bd4ec43fb699d7c114da3bc53834f2 | 7ee814c48358ab657a6c866e7aebf8459e061927a93e89c2042939d18b7a4b21 |
| `3.4.0-dev-e4c2ad15` | [Download](https://github.com/Dispatcharr/Plugins/releases/download/dispatcharr-exporter-3.4.0-dev-e4c2ad15/dispatcharr-exporter-3.4.0-dev-e4c2ad15.zip) | Dec 14 2026, 14:31 UTC | [`d9df6d5d`](https://github.com/Dispatcharr/Plugins/commit/d9df6d5d72c6a5488054ff58f958fac6851fd308) | aa71e66110bda67c79543e6175776d70 | e60ff791c6d8042e9d5781554c7f3fd49e7a8711e9dc679a383b3a70b14ff621 |

---

**Source:** [Browse Plugin](https://github.com/Dispatcharr/Plugins/tree/main/plugins/dispatcharr-exporter)

**Metadata:** [View full manifest](./manifest.json)
