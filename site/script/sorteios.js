// The bot's 720 x 360 frames are packed five per row. Only the current roll is decoded.
const load = async (name) => {
  const image = new Image();
  image.src = "images/sorteios/" + name;
  await image.decode();
  return image;
};

let atlas, releaseTimer;
async function numbers() {
  if (!atlas) {
    const image = await load("numeros.webp");
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    const context = canvas.getContext("2d");
    context.drawImage(image, 0, 0);
    atlas = context.getImageData(0, 0, image.width, image.height).data;
  }
  // Keep the decoded texture for consecutive rolls only.
  clearTimeout(releaseTimer);
  releaseTimer = setTimeout(() => { atlas = null; }, 15000);
  return atlas;
}

// Same face numbering as dados._numeracao. Face zero lands facing the viewer.
function numbering(sides, result) {
  const values = Array.from({length: sides}, (_, i) => i + 1);
  values[0] = result;
  values[result - 1] = 1;
  if (sides === 20 && result !== 1 && result !== 20) {
    [values[19], values[20 - result]] = [values[20 - result], values[19]];
  }
  return values;
}

// Inverse perspective from dados._projetar. Sample the bot's silver or blue glyph
// four times per pixel to soften the edges of numbers on slanted faces.
function drawFace(pixels, texture, face, value, x0, y0) {
  const [index, left, top, width, height, ratio, a,b,c,d,e,f,g,h] = face;
  const layer = pixels.data;
  const glyph = value - 1 + (index === 0 ? 100 : 0);
  const start = (Math.floor(glyph / 10) * 114 * 1980 + (glyph % 10) * 198) * 4;
  const sy = Math.max(114, (value < 10 ? 75 : value < 100 ? 129 : 198) * ratio);
  const sx = sy / ratio;
  for (let y = 0; y < height; y++) {
    let offset = ((top - y0 + y) * pixels.width + left - x0) * 4;
    for (let x = 0; x < width; x++, offset += 4) {
      let r = 0, green = 0, blue = 0, alpha = 0;
      for (let i = 0; i < 4; i++) {
        const u = x + .25 + (i % 2) * .5;
        const v = y + .25 + (i >> 1) * .5;
        const inverse = 1 / (1 + g*u + h*v);
        const tx = Math.floor(99 + sx * (a*u + b*v + c) * inverse);
        const ty = Math.floor(57 + sy * (d*u + e*v + f) * inverse);
        if (tx < 0 || tx >= 198 || ty < 0 || ty >= 114) continue;
        const p = start + (ty * 1980 + tx) * 4;
        const opacity = texture[p + 3];
        r += texture[p] * opacity;
        green += texture[p + 1] * opacity;
        blue += texture[p + 2] * opacity;
        alpha += opacity;
      }
      if (!alpha) continue;
      layer[offset] = r / alpha;
      layer[offset + 1] = green / alpha;
      layer[offset + 2] = blue / alpha;
      layer[offset + 3] = alpha / 4;
    }
  }
}

async function labels(sides, result) {
  const [{default: frames}, texture] = await Promise.all([
    import("../images/sorteios/d" + sides + ".js"), numbers()
  ]);
  const values = numbering(sides, result);
  const overlay = document.createElement("canvas");
  // Only upload the rectangle that can contain digits, at native resolution.
  let x0 = 720, y0 = 360, x1 = 0, y1 = 0;
  for (const frame of frames) {
    for (const [, x, y, width, height] of frame) {
      x0 = Math.min(x0, x);
      y0 = Math.min(y0, y);
      x1 = Math.max(x1, x + width);
      y1 = Math.max(y1, y + height);
    }
  }
  overlay.width = x1 - x0;
  overlay.height = y1 - y0;
  const ctx = overlay.getContext("2d");
  const pixels = ctx.createImageData(overlay.width, overlay.height);
  return (context, frame) => {
    pixels.data.fill(0);
    for (const face of frames[frame]) drawFace(pixels, texture, face, values[face[0]], x0, y0);
    ctx.putImageData(pixels, 0, 0);
    context.drawImage(overlay, x0, y0);
  };
}

export async function play(canvas, sides, value, signal) {
  const name = !sides ? value.toLowerCase() : sides === 6 ? "d6-" + value : "d" + sides;
  const [sheet, paint] = await Promise.all([
    load(name + ".webp"), sides > 6 ? labels(sides, value) : null
  ]);
  if (signal.aborted) return;
  const ctx = canvas.getContext("2d", {alpha:false});
  const last = !sides ? 28 : sides === 100 ? 18 : 22;
  const duration = !sides ? 1600 : sides === 100 ? 1080 : 1100;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const draw = (frame) => {
    ctx.drawImage(sheet, frame % 5 * 720, Math.floor(frame / 5) * 360, 720, 360, 0, 0, 720, 360);
    if (paint) paint(ctx, frame);
  };
  draw(reduced ? last : 0);
  canvas.hidden = false;
  if (reduced) return;

  await new Promise((resolve, reject) => {
    const start = performance.now();
    let timer;
    function advance() {
      const elapsed = performance.now() - start;
      const frame = Math.min(last, Math.floor(elapsed * last / duration));
      try {
        draw(frame);
      } catch (error) {
        signal.removeEventListener("abort", finish);
        reject(error);
        return;
      }
      // Match the bot's two-second lock, including the still frame at the end.
      if (frame === last) timer = setTimeout(finish, Math.max(0, 2000 - elapsed));
      else timer = setTimeout(advance, Math.ceil((frame + 1) * duration / last - elapsed));
    }
    function finish() {
      clearTimeout(timer);
      signal.removeEventListener("abort", finish);
      resolve();
    }
    signal.addEventListener("abort", finish, {once:true});
    timer = setTimeout(advance, Math.ceil(duration / last));
  });
}
