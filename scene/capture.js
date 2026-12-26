const { chromium } = require("playwright"),
  fs = require("fs"),
  http = require("http"),
  path = require("path");
(async () => {
  const [, , s, a, b] = process.argv;
  const sv = http
    .createServer((q, r) => {
      const f = path.join(__dirname, decodeURIComponent(q.url.split("?")[0]));
      fs.readFile(f, (e, d) => {
        r.writeHead(e ? 404 : 200, { "content-type": f.endsWith("js") ? "text/javascript" : "text/html" });
        r.end(d);
      });
    })
    .listen(0);
  const br = await chromium.launch({
    args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
  });
  const p = await br.newPage({ viewport: { width: 1280, height: 720 } });
  p.on("console", (m) => m.type() == "error" && console.log(m.text()));
  p.on("pageerror", (e) => console.log(String(e)));
  await p.goto(`http://localhost:${sv.address().port}/scene.html?s=${s}`);
  await p.waitForFunction("window.ready", { timeout: 40000 });
  fs.mkdirSync("frames/" + s, { recursive: true });
  const t0 = Date.now();
  for (let i = +a; i < +b; i++) {
    const o = await p.evaluate((i) => frame(i), i);
    const n = `frames/${s}/${String(i).padStart(4, "0")}`;
    fs.writeFileSync(n + ".jpg", Buffer.from(o.url.split(",")[1], "base64"));
    fs.writeFileSync(n + ".dep", Buffer.from(o.depth, "base64"));
    fs.writeFileSync(n + ".json", JSON.stringify(Array.from(o.m)));
  }
  console.log(s, b - a, "frames", Date.now() - t0, "ms");
  await br.close();
  sv.close();
})();
