# Photographic plates

The guide uses these photographs under the [Pexels licence](https://www.pexels.com/license/). The software licence excludes the photographs. The JPEGs here are finished guide illustrations.

| Source | What to inspect |
|---|---|
| [Sunlit portrait](https://www.pexels.com/photo/33003462/) | Cover, Vision3 500T and Kodak 2383 |
| [Red jacket](https://www.pexels.com/photo/1681010/) | Skin tone, fabric saturation and shadow separation |
| [Shopping street](https://www.pexels.com/photo/1486222/) | Vertical lines and corner falloff |
| [Night signs](https://www.pexels.com/photo/2506923/) | Highlight spread against deep shadows |

To refresh, save each source in `build/stock/ID.jpg` using the URL pattern
`https://images.pexels.com/photos/ID/pexels-photo-ID.jpeg?auto=compress&cs=tinysrgb&w=1200`.
With NumPy and Pillow installed, run `python3 tools/guide_figs.py` followed by
`python3 tools/make_guide.py`. The ordinary build reuses the finished plates offline.
