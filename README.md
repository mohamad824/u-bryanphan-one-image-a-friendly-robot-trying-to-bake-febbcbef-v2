[![make.fun · u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/mohamad824/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef-v2/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/mohamad824/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef-v2/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

# Ta-Da! The Lopsided Loaf

A tiny, earnest kitchen robot — dusted in flour, chef hat knocked askew,
standing on a stool for height — proudly hoists a hilariously lopsided
sourdough loaf nearly twice its own size: tall proud dome on one side,
drooping cheek and a flopped-over ear on the other, still steaming from
the glowing oven beside it.

`main.py` paints the 1024x1024 picture procedurally with only the Python
standard library. Signed-distance shapes (scanline ellipses and rounded
rectangles, capsules, polygons, beziers) are blended into an RGB buffer
with anti-aliased edges, then encoded as a PNG by hand with `zlib` and
`struct`. No image libraries, no randomness without a fixed seed: every
run writes the identical file to `/output/entry.png`.
