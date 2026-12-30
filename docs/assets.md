# Aset visual Quo Vadis

## Ruang Main Agent

Ilustrasi [public/agent.png](../public/agent.png) dihasilkan dengan ImageGen bawaan menggunakan [public/office.png](../public/office.png) sebagai referensi. Posisi karakter menyisakan bagian kanan untuk percakapan. Antarmuka, teks dan kontrol diatur di HTML, CSS dan JavaScript.

### Prompt ilustrasi

```text
Reframe the provided Quo Vadis office illustration as an immersive close view of the center workstation, a landscape 16:9 pixel art background for the Main Agent room. Match the original crisp retro pixel clusters, indigo shadows and glowing violet, pink and amber twilight. Put the same black-haired agent in a purple hoodie and violet headphones, seated in three-quarter back view facing right, entirely in the LEFT THIRD. Center the head around x=20%, y=43%, with both hands on a keyboard and a coffee mug on the wooden desk. Show the vivid city through the window, a hanging vine, and a warm little desk lamp. Keep the right 60% quiet and dark, with the widescreen monitors and soft ambient light behind where the web app will overlay chat. A continuous scene filling all edges. No other people, no text, no UI, no logos, no borders or split panels.
```

## Rak buku Atlas

ImageGen bawaan menghasilkan [rak layar lebar](../public/bookshelf.png), [rak layar tegak](../public/bookshelf-mobile.png) dan [sampul](../public/atlas-cover.png). Versi tegak memakai rak lebar sebagai referensi. [UI Atlas](../atlas/ui.js) mengisi rak dari katalog. Warna sampul, tulisan, siluet dan tombol tambah diatur di antarmuka. [Ilustrasi lama](../atlas/art/library-original.png) diarsipkan di luar aset publik.

### Prompt rak layar lebar

```text
Design an original panoramic 16:9 pixel-art background for a cozy desktop game's library at twilight. A very close frontal view of a gorgeous empty walnut bookshelf. Absolutely NO BOOKS anywhere. The actual interactive books will be drawn by the app later. Straight-on symmetrical orthographic elevation, no camera tilt. One wide, tall, completely empty main shelf compartment takes up the middle 72 percent of the image width. The back of this open shelf is deep dark plum vertical wooden planks with subtle wood grain and violet shadows. The top wooden crosspiece is near 14% of image height. The horizontal shelf board WHERE THE BOOKS WILL STAND spans across the frame at about 66% height with a warm flat top, a chunky carved wooden front edge catching honey-gold light, and little brass diamond details. Beneath it a row of closed dark paneled cabinet doors with brass pulls. No vertical dividers across the central open bay. Beautiful carved side posts, warm golden brass inlays, a small subtle gold north star motif at top center on the wood cornice. Frame the outer edges with atmospheric details, trailing lush green ivy, a glowing amber hanging lantern on each outer side post and slim glimpses of a deep violet and pink sunset city skyline through windows at the far edges. Keep the broad middle empty and dark enough for interactive elements. Cozy cinematic lighting with luminous pools of light, jewel purples and warm amber. Expert handcrafted retro 16-bit game environment, crisp visible square pixel clusters, stepped outlines, deliberate dithering and rich intricate detailing, high contrast, beautifully polished. Full bleed illustration. No objects resting on shelf, no books, no people, no lettering, no icons, no interface, no logo, no watermark.
```

### Prompt rak layar tegak

```text
Recompose this exact empty pixel-art walnut bookshelf as a VERTICAL 9:16 portrait illustration for the phone version of the same game. Preserve the dark plum carved wooden planks, golden star ornament, amber lanterns and vines on both sides and crisp pixel art palette. Keep a close straight-on symmetrical view, the cabinet spans the entire image width. Crucial layout: ONE single empty rectangular open compartment only, spanning the middle 80% of width, with the flat board where books will stand at 65% of image height, and the top border of its back panel at 27% height. BOTH of the original lit lanterns are small and perched on the very far edges, one at each side, do not obstruct the wide open bay. The space ABOVE the compartment has an ornate carved crest with the gold north star motif, lots of trailing ivy, and a little view of the magical night city skyline out the window at the top. BELOW the shelf show a pair of closed wooden cupboard doors with brass pulls. Do not add any books, dividers, extra shelves, text, interface or other objects inside the dark empty compartment. The interactive books will be drawn separately in code. Full bleed, a tall portrait crop, no borders.
```

### Prompt sampul

```text
One isolated pixel art sprite of a single very beautiful antique teal leather book standing upright on its bottom edge, seen STRAIGHT ON from the front. Video game inventory asset, portrait 2:3 aspect ratio. Transparent background, crop close to edges of the book. Show the entire book with square corners and slight visible thickness of the left spine, top of ivory pages barely visible. Dark turquoise and emerald leather, brass corner caps, gilded tooling, double fine gold border, warm rim lighting, golden glints. Embossed ornate compass rose in gold with sparkling emerald jewel at its center and a few tiny stars around it. The compass rose is small, centered horizontally and in the UPPER THIRD of the cover. The lower half inside the gilt border MUST REMAIN CLEAN DARK TEAL LEATHER, intentionally blank space, a title will be added in code. Absolutely no letters, writing, labels, ribbons, banner, title, glyphs or text anywhere. Match a richly illustrated magical 16-bit retro RPG library, crisp obvious step pixels, small square pixel clusters, artful dithering, deeply shaded jewel tones. Not a smooth vector, no environment, no ground, no shadows outside book. No tilt, avoid perspective, aligned vertically and horizontally.
```
