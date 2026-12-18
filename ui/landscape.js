// A deterministic pen-and-ink landscape, drawn once at high resolution.
(() => {
  const ctx = document.querySelector("canvas").getContext("2d");
  ctx.scale(2, 2);
  let state = 47;
  function random() {
    state = (state * 16807) % 2147483647;
    return state / 2147483647;
  }
  const ink = "#84abff";
  ctx.fillStyle = "#ff9166";
  ctx.beginPath();
  ctx.arc(411, 65, 34, 0, Math.PI * 2);
  ctx.fill();
  for (let i = 0; i < 4200; i++) {
    const x = random() * 68 - 34, y = random() * 68 - 34;
    if (x*x + y*y < 1156) {
      ctx.fillStyle = random() > 0.5 ? "#fff3" : "#b331001c";
      ctx.fillRect(x+411, y+65, 0.7, 0.7);
    }
  }
  ctx.strokeStyle = "#d2e2ff";
  for (const [x,y,w] of [[321,47,6],[341,39,4],[306,35,4],[352,53,3]]) {
    ctx.beginPath();
    ctx.moveTo(x-w, y-2);
    ctx.quadraticCurveTo(x-2, y-2, x, y+1);
    ctx.quadraticCurveTo(x+2, y-3, x+w, y-3);
    ctx.stroke();
  }

  function ridge(points, density, trees) {
    const heights = [];
    let i = 1, noise = 0;
    for (let x = 0; x < 720; x++) {
      if (x > points[i][0]) i++;
      const [a,b] = points[i-1], [c,d] = points[i];
      noise = noise * 0.91 + (random() - 0.5) * 3.4;
      heights[x] = b + (d-b)*(x-a)/(c-a) + noise + Math.sin(x/6)*1.3;
    }
    ctx.fillStyle = "#101217";
    ctx.beginPath();
    heights.forEach((h,x) => ctx.lineTo(x,h));
    ctx.lineTo(720,185);
    ctx.lineTo(0,185);
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.fillStyle = ink;
    for (let x = 1; x < 719; x++) {
      const y = heights[x];
      const slope = heights[Math.max(0,x-14)] - y;
      ctx.globalAlpha = density * (slope > 0 ? 0.52 : 1);
      for (let k = 0; k < 40; k++) {
        const u = random() * 60;
        ctx.lineWidth = 0.35 + random() * 0.5;
        ctx.beginPath();
        ctx.moveTo(x + u*0.55, y + u);
        ctx.lineTo(x + u*0.55 + random()*2, y+u + random()*4);
        ctx.stroke();
      }
      if (trees && random() < 0.44) {
        const h = random() ** 3 * trees + 3;
        for (let t = 0; t < h; t += 0.6) {
          const w = (0.04 + random()*0.17) * t;
          ctx.fillRect(x-w,y-h+t+2,w*2,1);
        }
      }
    }
    ctx.globalAlpha = 1;
  }
  ridge([[0,160],[104,98],[145,109],[235,67],[281,91],[319,74],[359,90],[380,78],[428,104],[514,55],[612,116],[720,153]],0.28,0);
  ridge([[0,139],[108,114],[159,87],[202,105],[250,82],[320,123],[385,110],[429,117],[505,90],[554,109],[602,98],[720,150]],0.55,3);
  ridge([[0,156],[103,101],[171,111],[246,138],[305,130],[376,151],[492,120],[570,99],[650,134],[720,150]],0.81,10);
  ridge([[0,153],[112,130],[172,137],[224,153],[310,169],[407,151],[463,156],[537,132],[610,120],[720,174]],1,25);

  ctx.globalCompositeOperation = "destination-in";
  const fade = ctx.createRadialGradient(360,92,0,360,92,355);
  fade.addColorStop(0.42, "#000");
  fade.addColorStop(0.76, "#000b");
  fade.addColorStop(1, "transparent");
  ctx.fillStyle = fade;
  ctx.fillRect(0,0,720,184);
  const mist = ctx.createLinearGradient(0,131,0,182);
  mist.addColorStop(0, "#000");
  mist.addColorStop(1, "transparent");
  ctx.fillStyle = mist;
  ctx.fillRect(0,0,720,184);
})();
