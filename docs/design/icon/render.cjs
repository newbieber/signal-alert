// SVG 원본에서 앱 아이콘과 iOS 시작 화면 PNG를 만들어 앱에 넣는다 (docs/adr/0032-app-icon-and-splash.md).
// 앱의 의존성이 아니다. sharp를 아무 임시 폴더에 설치하고, 그 폴더에서 이 파일을 실행한다:
//   npm install sharp
//   node <레포>/docs/design/icon/render.cjs
const fs = require('node:fs');
const path = require('node:path');
const sharp = require(require.resolve('sharp', { paths: [process.cwd()] }));

const app = path.join(__dirname, '../../../app');
const res = path.join(app, 'android/app/src/main/res');
const assets = path.join(app, 'ios/Runner/Assets.xcassets');
const render = (svg, size) => sharp(path.join(__dirname, svg), { density: Math.max(72, (72 * size) / 512) }).resize(size, size);

async function main() {
  // iOS 아이콘. 크기 목록은 Contents.json이 정한다. 투명도가 있으면 스토어가 거절해서 뺀다.
  const iconset = path.join(assets, 'AppIcon.appiconset');
  for (const { size, scale, filename } of JSON.parse(fs.readFileSync(path.join(iconset, 'Contents.json'))).images) {
    const pixels = Math.round(parseFloat(size) * parseInt(scale));
    await render('signal-icon.svg', pixels).flatten({ background: '#1C1915' }).removeAlpha().png().toFile(path.join(iconset, filename));
  }

  // iOS 시작 화면 그림 (288pt).
  for (const [scale, suffix] of [[1, ''], [2, '@2x'], [3, '@3x']]) {
    await render('signal-splash.svg', 288 * scale).png().toFile(path.join(assets, `LaunchImage.imageset/LaunchImage${suffix}.png`));
  }

  // 안드로이드: 7 이하용 네모 아이콘(48dp)과 적응형 아이콘의 앞면·한 가지 색(108dp).
  for (const [name, scale] of Object.entries({ mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 })) {
    const dir = path.join(res, `mipmap-${name}`);
    const size = 48 * scale;
    const mask = Buffer.from(`<svg width="${size}" height="${size}"><rect width="${size}" height="${size}" rx="${size * 0.2}"/></svg>`);
    await render('signal-icon.svg', size).composite([{ input: mask, blend: 'dest-in' }]).png().toFile(path.join(dir, 'ic_launcher.png'));
    await render('signal-icon-android-foreground.svg', 108 * scale).png().toFile(path.join(dir, 'ic_launcher_foreground.png'));
    await render('signal-icon-monochrome.svg', 108 * scale).png().toFile(path.join(dir, 'ic_launcher_monochrome.png'));
  }
}

main();
