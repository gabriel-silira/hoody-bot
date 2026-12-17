// Native cartoon cels. The source illustration is never redrawn or resampled
// by the animation. Only its moving details occupy high-density canvases.
const art = document.querySelector(".cartoon-art");
const scene = art.parentElement;
const image = art.querySelector("img");
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
const { PI, sin, cos, pow } = Math,
  T = 2 * PI;
const W = 1776,
  H = 888;
let seed = 414;
const rand = () => (seed = (1664525 * seed + 1013904223) >>> 0) / 4294967296;

function layer(name, x, y, width, height) {
  const node = document.createElement("canvas");
  node.className = name;
  node.setAttribute("aria-hidden", "true");
  node.style.top = (y / H) * 100 + "%";
  node.style.height = (height / H) * 100 + "%";
  const ctx = node.getContext("2d");
  return {
    node,
    ctx,
    size(scale, left = x) {
      node.style.left = (left / W) * 100 + "%";
      node.style.width = ((x + width - left) / W) * 100 + "%";
      const span = x + width - left;
      node.width = Math.ceil(span * scale);
      node.height = Math.ceil(height * scale);
      ctx.setTransform(
        node.width / span,
        0,
        0,
        node.height / height,
        (-left * node.width) / span,
        (-y * node.height) / height,
      );
    },
    clear() {
      ctx.clearRect(x, y, width, height);
    },
  };
}

const air = layer("air", 0, 0, W, H);
const cape = layer("cape", 792, 470, W - 792, H - 470);
const face = layer("eyes", 1188, 361, 244, 124);
const layers = [air, cape, face];
const flights = [];
let g;
const clamp = (v) => Math.max(0, Math.min(1, v));
const ease = (v) => ((v = clamp(v)), v * v * (3 - 2 * v));
const fade = (p, d = 0.15) => ease(p / d) * ease((1 - p) / d);

const paths = new Map();
const path = (d, col) => {
  if (!paths.has(d)) paths.set(d, new Path2D(d));
  g.fillStyle = col;
  g.fill(paths.get(d));
};
function dot(x, y, r, col) {
  g.beginPath();
  g.arc(x, y, r, 0, T);
  g.fillStyle = col;
  g.fill();
}
function grad(x, y, u, v, colors) {
  const c = cape.ctx.createLinearGradient(x, y, u, v);
  colors.forEach((s, i) => c.addColorStop(i / (colors.length - 1), s));
  return c;
}
const paint = cape.ctx && {
  trail: grad(-208, 0, 0, 0, ["#2454ff00", "#539aff", "#ebffff"]),
  trailCore: grad(-150, 0, 0, 0, ["#69ceff00", "#fff"]),
  trim: grad(900, 810, 1080, 736, ["#172052", "#242f70", "#131847"]),
  pleats: grad(1080, 702, 1240, 888, ["#101641", "#222d69", "#1a2055"]),
  scarf: grad(1020, 615, 1510, 702, ["#101541", "#222e70", "#151c51"]),
  highlight: grad(1020, 642, 1140, 674, ["#ffffff", "#e4ecff", "#a0b9ff"]),
  edge: grad(1442, 0, 1642, 0, ["#38ccec", "#beffff", "#ffffff"]),
  silk: grad(1440, 650, 1770, 680, ["#1b225d", "#263274", "#151d53"]),
  shadow: grad(1580, 660, 1740, 800, ["#101642", "#23317a", "#121947"]),
  hem: grad(1410, 742, 1768, 876, ["#0b1137", "#1f2966", "#162053"]),
  iris: grad(0, -1, 0, 1, ["#021052", "#001c88", "#003fcd"]),
};

// Unit gradients follow the current transform and can be shared across layers.
const glows = new Map();
function halo(x, y, r, col, alpha) {
  if (alpha <= 0) return;
  let glow = glows.get(col);
  if (!glow) {
    glow = g.createRadialGradient(0, 0, 0, 0, 0, 1);
    glow.addColorStop(0, col);
    glow.addColorStop(0.29, col + "75");
    glow.addColorStop(1, col + "00");
    glows.set(col, glow);
  }
  g.save();
  g.translate(x, y);
  g.scale(r, r);
  g.globalAlpha *= clamp(alpha);
  g.fillStyle = glow;
  g.fillRect(-1, -1, 2, 2);
  g.restore();
}
const diamond = new Path2D("M0 -1 Q.12 -.14 1 0 Q.14 .11 0 1 Q-.13 .13 -1 0 Q-.12 -.13 0 -1 Z");
function star(x, y, r, a, k = 1, col = "#f6fdff") {
  g.save();
  g.translate(x, y);
  g.rotate(a);
  g.scale(r, r * k);
  g.fillStyle = col;
  g.fill(diamond);
  g.restore();
}
const flecks = Array.from({ length: 70 }, () => ({
  x: rand(),
  y: rand(),
  p: rand(),
  z: rand(),
  j: rand() * T,
}));
// x, y, radius, start and duration in seconds, peak intensity.
// Leave quiet gaps between glints within the 12-second scene loop.
const glints = [
  [939, 423, 29, 0, 1.85, 0.94],
  [1648, 385, 18, 2.04, 1.26, 0.88],
  [1198, 64, 20, 3.79, 1.48, 0.78],
  [883, 494, 9, 5.38, 1.05, 0.84],
  [1724, 278, 27, 6.94, 1.91, 1],
  [962, 619, 20, 9.05, 1.24, 0.86],
  [1135, 150, 18, 10.56, 1.29, 0.8],
];
// Visible sky along the flight paths, traced in illustration coordinates.
// Clip the stationary parent so the head, trail and glow pass behind Hoody.
const flightSky = [
  [0, 0], [W, 0], [W, 120], [1260, 124], [1238, 130],
  [1214, 142], [1192, 158], [1172, 176], [1151, 199],
  [1135, 222], [1114, 261], [1098, 258], [1074, 262],
  [992, 144], [982, 136], [974, 134], [962, 134],
  [950, 137], [936, 144], [923, 154], [914, 166],
  [909, 178], [909, 191], [914, 202], [983, 300], [0, 300],
];

// Paint each streak once. Only opacity and position change during flight,
// so the browser can interpolate at display refresh independently of the cels.
function mountStars() {
  const field = document.createElement("div");
  field.className = "shooting-stars";
  field.setAttribute("aria-hidden", "true");
  const skyHeight = 300;
  field.style.height = (skyHeight / H) * 100 + "%";
  const outline = flightSky.map(([x, y]) => `${(100 * x) / W}% ${(100 * y) / skyHeight}%`);
  field.style.clipPath = `polygon(${outline.join(", ")})`;
  art.append(field);
  const cycle = 14;
  // At most two trails overlap. Reuse their canvases between passes.
  const tracks = [
    [
      [0, 2.65, 510, 10, 438, 209, 0.95],
      [3.85, 2.55, 740, 19, 378, 185, 0.88],
      [6.88, 2.9, 382, 4, 493, 235, 0.78],
      [11.03, 2.76, 690, 15, 422, 206, 1],
    ],
    [
      [0.62, 2.28, 805, 1, 363, 172, 0.72],
      [8.12, 2.16, 940, 16, 287, 133, 0.64],
    ],
  ];
  for (const track of tracks) {
    const streak = layer("streak", 0, 0, 240, 64);
    const { node, ctx } = streak;
    streak.size(2);
    node.style.height = (64 / skyHeight) * 100 + "%";
    g = ctx;
    g.translate(208, 32);
    path("M0 -2.6 L-208 0 L0 2.6Z", paint.trail);
    path("M0 -1.2 L-150 0 L0 1.2Z", paint.trailCore);
    halo(0, 0, 32, "#418cff", 0.82);
    halo(0, 0, 15, "#8adfff", 0.92);
    star(0, 0, 10, -0.2, 1.18);
    field.append(node);

    const frames = [];
    for (const [start, duration, x, y, dx, dy, size] of track) {
      const angle = Math.atan2(dy, dx);
      const position = (p) => {
        const left = ((x - 208 + p * dx) / 240) * 100;
        const top = ((y - 32 + p * dy) / 64) * 100;
        return `translate(${left}%, ${top}%) rotate(${angle}rad) scale(${size})`;
      };
      frames.push(
        { offset: start / cycle, opacity: 0, transform: position(0) },
        { offset: (start + 0.23 * duration) / cycle, opacity: 1 },
        { offset: (start + 0.65 * duration) / cycle, opacity: 1 },
        { offset: (start + duration) / cycle, opacity: 0, transform: position(1) },
      );
    }
    if (frames[0].offset) frames.unshift({ ...frames[0], offset: 0 });
    frames.push({ ...frames[frames.length - 1], offset: 1 });
    flights.push(node.animate(frames, { duration: cycle * 1000, iterations: Infinity }));
  }
}

function sky(t) {
  g.save();
  g.globalCompositeOperation = "lighter";
  // Keep light shafts off the avatar so the ink stays crisp.
  halo(1000 + 65 * sin(t), 115, 190, "#3878ff", 0.06 + 0.04 * cos(t * 2));
  // The WebP already contains the star outlines. Pulse only the light.
  const seconds = (12 * t) / T;
  for (const [x, y, r, start, duration, peak] of glints) {
    const progress = (seconds - start) / duration;
    if (progress <= 0 || progress >= 1) continue;
    const p = peak * ease(progress / 0.38) * ease((1 - progress) / 0.62);
    halo(x, y, r * 2.65, "#438bff", 0.55 * p);
    halo(x, y, r * 0.94, "#ffffff", 0.58 * p * p);
  }
  g.restore();
}
let skyLeft = 0;
const farDust = flecks.filter(s => s.z >= 0.25);
const nearDust = flecks.filter(s => s.z < 0.25);
function dust(t, near) {
  g.save();
  g.globalCompositeOperation = "lighter";
  for (const s of near ? nearDust : farDust) {
    const depth = 1 + s.z * 4;
    const p = (s.p + t / T) % 1;
    const x = s.x * 1900 - 130 + ((p - 0.5) * 268) / depth + (sin(p * T + s.j) * 30) / depth;
    if (x < skyLeft - 20 || x > W + 20) continue;
    const y = s.y * 1080 - 60 - (p * 296) / depth + 12 * sin(2 * T * p + s.j);
    if (y < -20 || y > H + 20) continue;
    const weight = (0.6 + 0.32 * cos(s.j + 3 * t)) * fade(p, 0.22);
    const clear = ease((x - 945) / 45) * ease((1635 - x) / 45) * ease((y - 160) / 45);
    const a = weight * (1 - clear) * (0.39 + 0.61 * ease((x - 720) / 110));
    if (a < 0.005) continue;
    const radius = (near ? 3.2 : 2.8) / depth;
    g.globalAlpha = a;
    if (near) halo(x, y, radius * 6, "#6bbaff", 0.42);
    if (near && s.z < 0.072) halo(x, y, 7, "#d9faff", 0.78);
    else dot(x, y, radius, "#dffaff");
  }
  g.restore();
}
// Billows in three depth planes with different drift rates.
function mist(t, front) {
  g.save();
  g.globalCompositeOperation = "lighter";
  for (let i = 0; i < 6; i++) {
    let a = t + i * 2.38;
    const x = ((i * 328) % 1900) + (front ? 105 : 51) * sin(a);
    if (x < skyLeft - 324 || x >= 1040) continue;
    const y = (front ? 794 : 736) + 30 * cos(a * 2) + 21 * sin(2 * t + i) - 0.12 * (x - 830);
    g.globalAlpha = ease((1040 - x) / 100);
    if (!g.globalAlpha) continue;
    g.save();
    g.translate(x, y);
    g.rotate(-0.23 + 0.05 * cos(a));
    g.scale(1, 0.19 + 0.06 * sin(t + i));
    halo(0, 0, 324, front ? "#579aff" : "#1c66ff", 0.12 + 0.07 * cos(a));
    g.restore();
  }
  g.restore();
}
const sclera = face.ctx?.createRadialGradient(0, 0, 30, 0, 0, 44);
sclera?.addColorStop(0, "#fdfdfd");
sclera?.addColorStop(0.45, "#fdfdfd");
sclera?.addColorStop(1, "#fdfdfd00");
function eyes(t) {
  const sec = (12 * t) / T;
  let shut = 0;
  for (const [at, duration] of [
    [2.25, 0.29],
    [6.36, 0.34],
    [9.49, 0.29],
    [9.9, 0.23],
  ]) {
    const q = (sec - at) / duration;
    if (q > 0 && q < 1) shut = Math.max(shut, ease(q / 0.39) * ease((1 - q) / 0.48));
  }
  // The pupils turn toward the passing light; the eyelids close in two arcs.
  const look = ease((sec - 2.25) / 0.8) * ease((8.8 - sec) / 0.76);
  for (const [x, y, r] of [
    [1244.8, 425.3, 32.4],
    [1377.6, 415.7, 31.7],
  ]) {
    g.save();
    g.translate(x, y);
    g.rotate(-0.07);
    dot(0, 0, 44, sclera);
    g.translate(-4 * look, (2.6 + 3.7 * sin(t * 2 - 1)) * look);
    const h = r * (1 - shut),
      y0 = shut * 5;
    if (h > 1) {
      g.save();
      g.beginPath();
      g.moveTo(-36, y0);
      g.quadraticCurveTo(0, y0 - h * 2.72, 36, y0);
      g.quadraticCurveTo(0, y0 + h * 2.7, -36, y0);
      g.closePath();
      g.clip();
      g.save();
      g.scale(r, r);
      dot(0, 0, 1, paint.iris);
      g.restore();
      let flash = pow(0.5 + 0.5 * cos(3 * t + 0.4), 4);
      halo(-2, 9, 28, "#008fff", 0.32 + 0.18 * flash);
      const ex = -1 - 3.6 * look,
        ey = -2 + 1.6 * look;
      halo(ex, ey, 22, "#7deaff", 0.27 + 0.52 * flash);
      star(ex, ey, 14 + 3 * flash, 0.06 + 0.14 * sin(2 * t), 1.1);
      dot(13, -14, 1.9, "#e8fcff");
      g.restore();
    }
    if (shut > 0.38) {
      g.beginPath();
      g.moveTo(-29, y0 - h * 0.68);
      g.quadraticCurveTo(0, y0 - h * 1.7 - 9, 29, y0 - h * 0.68);
      g.strokeStyle = "#08174b";
      g.lineWidth = 6 * shut;
      g.lineCap = "round";
      g.stroke();
    }
    g.restore();
  }
}

const ink = "#020513";

// Ink one fold. Pairs specify a line, a quadratic or a cubic Bézier.
function fold(color, start, ...segments) {
  g.beginPath();
  g.moveTo(...start);
  for (const segment of segments) {
    if (segment.length === 6) g.bezierCurveTo(...segment);
    else if (segment.length === 4) g.quadraticCurveTo(...segment);
    else g.lineTo(...segment);
  }
  g.closePath();
  g.fillStyle = color;
  g.fill();
}

function drape(wave, joint) {
  // The hem responds later than the shoulder. Keep the outline outside
  // the still silhouette even when the left panel curls back in.
  const shoulder = 8 * wave(-3.6);
  const left = 23 * wave(-2.4);
  const chest = 14 * wave(-1.65);
  const middle = 29 * wave(-0.55);
  const right = 24 * wave(0.5);
  const tip = 828 + left;
  const { x, y } = joint;
  const rim = [900 + left, 803, x - 71, y + 61, x, y];
  const crest = [x + 23, y - 20, x + 40, y - 23];
  fold(
    ink,
    [1054, 670],
    [1400, 648],
    [1640, 900],
    [tip, 900],
    [887 + left, 799, x - 80, y + 54, x - 16, y - 3],
    [x + 9, y - 23, 1054, 670],
  );
  fold(
    paint.trim,
    [tip + 15, 900],
    rim,
    crest,
    [x + 54, y - 25.5, x + 60, y - 22, x + 68, y - 16],
    [1045 + shoulder, 772, 960 + left, 817, 918 + left, 900],
  );
  fold(
    "#fbfdff",
    [tip + 15, 900],
    rim,
    crest,
    [x - 5, y + 27, 920 + left, 808, tip + 25, 900],
  );

  // The deep pocket under the scarf feeds into the central pleats.
  const navy = paint.pleats;
  fold(
    navy,
    [962 + left, 900],
    [1026 + left, 822, 1076 + shoulder, 761, 1104, 717],
    [1140 + chest, 723, 1092 + chest, 828, 1159 + chest, 810],
    [1209 + chest, 795, 1275 + chest, 749, 1317, 718],
    [1296 + chest, 774, 1264 + middle, 825, 1224 + middle, 857],
    [1293 + middle, 808, 1312 + chest, 757, 1339, 709],
    [1372 + chest, 776, 1302 + middle, 859, 1243 + middle, 900],
    [1049 + middle, 900],
    [1063 + middle, 868, 1102 + middle, 832],
    [1054 + middle, 851, 1012 + middle, 900],
  );
  fold(
    "#83dcff",
    [1014 + left, 841],
    [1059 + shoulder, 779, 1088 + shoulder, 744],
    [1064 + shoulder, 785, 1014 + left, 841],
  );
  fold(
    "#fff",
    [1083 + middle, 882],
    [1140 + middle, 830, 1201 + chest, 839, 1259 + chest, 785],
    [1195 + chest, 873, 1165 + middle, 833, 1083 + middle, 882],
  );
  fold(
    "#080e2e",
    [1134 + chest, 757],
    [1175 + chest, 798, 1219 + chest, 766, 1287, 729],
    [1143 + chest, 834, 1134 + chest, 814, 1134 + chest, 757],
  );
  fold(
    navy,
    [1352, 700],
    [1380 + chest, 782, 1356 + right, 862, 1324 + right, 900],
    [1451 + right, 900],
    [1403 + right, 822, 1399 + chest, 743, 1352, 700],
  );
  fold(
    "#101744",
    [1412 + chest, 779],
    [1455 + right, 837, 1516 + right, 868, 1583 + right, 900],
    [1478 + right, 900],
    [1449 + right, 857, 1412 + chest, 779],
  );
}

function collar(wave, joint) {
  // The upper edge stays fastened at the V of the hood.
  const { x, y } = joint;
  const l = y - 727,
    c = 9 * wave(-2.3),
    r = 7 * wave(-0.6);
  const low = 13 * wave(-1.5),
    pull = x - 1030;
  const blue = paint.scarf;
  const light = paint.highlight;
  fold(
    ink,
    [1265, 627],
    [1172, 603, 1107, 591 + l, 1056, 599 + l],
    [1023 + pull, 603 + l, 1004, 627 + l, 1019, 655 + l],
    [997 + pull, 676 + l, x - 37, y - 24, x - 16, y - 3],
    [x, y - 3],
    [x + 30, y - 31, x + 52, y - 28],
    [x + 102, y - 21, 1165, 816 + low, 1325, 715 + c],
    [1400, 668 + r, 1454, 681 + r, 1564, 652 + r],
    [1561, 616 + r, 1550, 604 + r, 1530, 596 + r],
    [1476, 572 + r, 1360, 601 + r, 1265, 627],
  );
  fold(
    blue,
    [1045, 653 + l],
    [1029 + pull, 590 + l, 1164, 604 + l, 1251, 629],
    [1202, 642 + c],
    [1147, 624 + l, 1087, 620 + l, 1045, 653 + l],
  );
  fold(
    light,
    [1039, 666 + l],
    [1011 + pull, 633 + l, 1035 + pull, 606 + l, 1084, 606 + l],
    [1051 + pull, 612 + l, 1033 + pull, 634 + l, 1050, 657 + l],
  );
  fold(
    blue,
    [x, y - 3],
    [998 + pull, 674 + l, 1043 + pull, 630 + l, 1172, 640 + c],
    [1081 + pull, 657 + l, 1023 + pull, 680 + l, x, y - 3],
  );
  fold(
    light,
    [x, y - 3],
    [992 + pull, 681 + l, 1031 + pull, 633 + l, 1159, 640 + c],
    [1078 + pull, 644 + l, 1011 + pull, 681 + l, x, y - 3],
  );
  fold(
    blue,
    [1129, 664 + c],
    [1252, 637, 1496, 544 + r, 1550, 647 + r],
    [1442, 559 + r, 1305, 720 + c, 1129, 664 + c],
  );
  fold(
    "#46dcff",
    [1459, 595 + r],
    [1514, 599 + r, 1553, 617 + r, 1552, 649 + r],
    [1541, 650 + r],
    [1532, 615 + r, 1501, 602 + r, 1459, 595 + r],
  );
  fold(
    "#080e2c",
    [1280, 696 + c],
    [1333, 668 + c, 1382, 628 + r, 1438, 622 + r],
    [1384, 639 + r, 1344, 681 + c, 1280, 696 + c],
  );
  fold(
    blue,
    [1068 + pull, 684 + l],
    [1121, 654 + c, 1214, 723 + low, 1308, 701 + c],
    [1226, 785 + low, 1168, 712 + c, 1068 + pull, 684 + l],
  );
  fold(
    "#19245d",
    [1093 + pull, 681 + l],
    [1154, 678 + c, 1197, 719 + low, 1284, 706 + c],
    [1203, 744 + low, 1141, 689 + c, 1093 + pull, 681 + l],
  );
}

// Reuse the exact same edge coordinates for the outlines and the fabric.
const edges = [1435, 1435, 1470, 1572, 1560, 1560].map(start => ({
  start, heights: new Float64Array(1 + Math.floor((1782 - start) / 5)),
}));

function mantle(t) {
  const breeze = 0.82 + 0.18 * sin(2 * t - 0.6);
  const phase = -5 * t + sin(2 * t) * 0.42;
  const wave = (offset) => breeze * (0.8 * sin(phase + offset) + 0.2 * sin(1.7 * offset - 8 * t));
  // A shared stitch keeps the scarf tip and shoulder trim together in every gust.
  const joint = { x: 1027 + 7 * wave(-2.9), y: 725 + 6 * wave(-3.8) };
  drape(wave, joint);
  collar(wave, joint);
  const seam = 7 * wave(-0.6);
  const ripple = 10 * wave(0.8);
  function curve(id, x) {
    const s = (x - 1435) / 341,
      depth = id * 0.18;
    const w = ease((s - 0.18) / 0.72);
    const phi = s * 5.9 + phase + depth;
    const lift = (sin(phi) * 35 + sin(10 * s - 8 * t - depth) * 8) * w * breeze + seam * (1 - w);
    const rim = (1 - cos(phi)) * 0.5 * w;
    switch (id) {
      case 0:
        return 656 + 4.4 * sin(7 * s) - 103 * ease((s - 0.19) / 0.72) + lift;
      case 1:
        return (
          657 +
          6.5 * sin(7 * s) -
          90 * ease((s - 0.19) / 0.72) +
          lift +
          4 * rim +
          5 * ease(s / 0.24)
        );
      case 2:
        return 693 + 18 * sin(5 * s) - 39 * ease((s - 0.33) / 0.6) + lift * 0.95;
      case 3:
        return 740 + 15 * sin(5 * s) - 50 * ease((s - 0.38) / 0.6) + lift * 0.9;
      case 4:
        return 776 - 8 * cos(2 * s) + 5 * sin(7 * s) + lift * 0.76;
      case 5:
        return (
          776 -
          8 * cos(2 * s) +
          5 * sin(7 * s) +
          lift * 0.76 +
          ease((s - 0.37) / 0.62) * (20 + 5 * rim)
        );
    }
  }
  for (const [id, { start, heights }] of edges.entries()) {
    for (let i = 0; i < heights.length; i++) heights[i] = curve(id, start + 5 * i);
  }
  function edge(id, offset = 0, reverse = false) {
    const { start, heights } = edges[id];
    for (let i = 0; i < heights.length; i++) {
      const j = reverse ? heights.length - i - 1 : i;
      g.lineTo(start + j * 5, heights[j] + offset);
    }
  }
  function fill(col) {
    g.closePath();
    g.fillStyle = col;
    g.fill();
  }
  // Dark scalloped bank behind the lifted hem.
  path(
    "M1549 646 Q1582 602 1620 604 C1644 565 1677 559 1696 558 Q1729 518 1778 523 L1778 887H1550Z",
    "#031981",
  );
  path("M1550 651Q1587 614 1639 609Q1713 550 1778 556L1778 887H1550Z", "#0745d9");
  g.beginPath();
  g.moveTo(1360, 670 + seam);
  g.quadraticCurveTo(1396, 645 + seam, 1435, 647 + seam);
  edge(0, -9);
  g.lineTo(1778, 896);
  g.lineTo(1540, 896);
  g.lineTo(1354, 682 + seam);
  fill(ink);
  g.beginPath();
  g.moveTo(1418, 654 + seam);
  edge(0);
  g.lineTo(1778, 700);
  g.lineTo(1510, 706);
  fill(paint.edge);
  g.beginPath();
  g.moveTo(1340, 676 + seam);
  g.bezierCurveTo(1385, 649 + seam, 1404, 653 + seam, 1435, edges[1].heights[0]);
  edge(1);
  g.lineTo(1778, 896);
  g.lineTo(1530, 896);
  g.lineTo(1383, 707 + seam);
  g.quadraticCurveTo(1358, 681 + seam, 1340, 676 + seam);
  fill(paint.silk);
  g.beginPath();
  g.moveTo(1325, 682 + seam);
  g.bezierCurveTo(1391, 663 + seam, 1434, 699 + seam, 1470, edges[2].heights[0]);
  edge(2);
  g.lineTo(1778, 900);
  g.lineTo(1555, 900);
  g.lineTo(1365, 706);
  fill(ink);
  g.beginPath();
  g.moveTo(1505, 744 + ripple);
  g.quadraticCurveTo(1542, 750 + ripple, 1572, edges[3].heights[0]);
  edge(3);
  g.lineTo(1778, 900);
  g.lineTo(1638, 900);
  g.quadraticCurveTo(1587, 762 + ripple, 1505, 744 + ripple);
  fill(paint.shadow);
  g.beginPath();
  g.moveTo(1364, 692 + seam);
  g.bezierCurveTo(1421, 725 + seam, 1491, 752 + ripple, 1560, edges[4].heights[0] - 10);
  edge(4, -10);
  g.lineTo(1778, 900);
  g.lineTo(1515, 900);
  fill(ink);
  g.beginPath();
  g.moveTo(1376, 702 + seam);
  g.bezierCurveTo(1449, 737 + seam, 1503, 759 + ripple, 1560, edges[5].heights[0]);
  edge(5);
  g.lineTo(1778, 900);
  g.lineTo(1648, 900);
  g.quadraticCurveTo(1465 + ripple * 2, 836 + ripple, 1376, 702 + seam);
  fill(paint.hem);
  g.beginPath();
  g.moveTo(1560, edges[4].heights[0]);
  edge(4);
  edge(5, 0, true);
  fill("#fcffff");
}

function drawAir(t) {
  sky(t);
  mist(t, false);
  dust(t, false);
  mist(t, true);
  dust(t, true);
}

function drawLayer(layer, painter, t) {
  g = layer.ctx;
  layer.clear();
  painter(t);
}

function render(frame) {
  const phase = ((frame % 288) / 288) * T;
  drawLayer(air, drawAir, phase);
  drawLayer(cape, mantle, phase);
  drawLayer(face, eyes, phase);
}

let frameId = 0,
  elapsed = 0,
  lastTime = 0,
  previousFrame = -1;
let enabled = !reduce.matches && !navigator.connection?.saveData;
let visible = false,
  ready = false,
  mounted = false;
let slowFrames = 0;

function sizeLayers() {
  const bounds = art.getBoundingClientRect();
  // Portrait layout clips the left half of the sky. Keep the same pixel density.
  if (!bounds.width) return;
  skyLeft = Math.max(0, Math.floor(W * (scene.getBoundingClientRect().left - bounds.left) / bounds.width));
  const density = Math.min(
    2,
    Math.max(0.5, (bounds.width * devicePixelRatio) / W),
  );
  // Soft ambient lights need fewer pixels than contours or eyes.
  air.size(Math.min(0.5, density / 2), skyLeft);
  face.size(density);
  cape.size(density);
  if (previousFrame >= 0) render(previousFrame);
}

function animate(now) {
  const delta = lastTime ? now - lastTime : 0;
  lastTime = now;
  elapsed += Math.min(delta, 100);
  const frame = Math.floor((elapsed * 24) / 1000);
  if (frame !== previousFrame) {
    // Back off automatically on sustained stalls.
    slowFrames = frame - previousFrame > 1 ? slowFrames + 1 : Math.max(0, slowFrames - 1);
    if (slowFrames > 12) {
      enabled = false;
      update();
      return;
    }
    render(frame);
    previousFrame = frame;
  }
  frameId = requestAnimationFrame(animate);
}

function update() {
  const play = ready && enabled && visible && !document.hidden;
  scene.toggleAttribute("data-playing", play);
  if (!play) {
    for (const flight of flights) flight.pause();
    cancelAnimationFrame(frameId);
    frameId = lastTime = slowFrames = 0;
    return;
  }
  if (!mounted) {
    mountStars();
    art.append(...layers.map((l) => l.node));
    mounted = true;
    sizeLayers();
    new ResizeObserver(sizeLayers).observe(art);
  }
  if (!frameId) {
    for (const flight of flights) flight.play();
    frameId = requestAnimationFrame(animate);
  }
}

function start() {
  ready = true;
  update();
}
if (layers.every((layer) => layer.ctx)) {
  reduce.addEventListener("change", () => {
    enabled = !reduce.matches && !navigator.connection?.saveData;
    update();
  });
  document.addEventListener("visibilitychange", update);
  new IntersectionObserver(
    ([entry]) => {
      visible = entry.isIntersecting && entry.intersectionRatio >= 0.1;
      update();
    },
    { threshold: 0.1 },
  ).observe(scene);
  if (image.complete && image.naturalWidth) start();
  else image.addEventListener("load", start, { once: true });
}
