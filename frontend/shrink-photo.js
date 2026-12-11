/* Shrink photos in the browser before upload: upright (from the phone's EXIF), longest side 2000 px, JPEG 85%.
   2000 px is the size our demo khata photo is read at (14/14 lines), so the AI still reads it well.
   A 3-6 MB phone photo becomes about 0.3-0.8 MB, so it uploads in seconds on slow Wi-Fi.
   Anything that can't be read here (e.g. HEIC) is sent as it is; the server resizes it too. */
window.__karobarShrink = async function (file, kind) {
  try {
    if (!(kind === "khata_photo" || kind === "bank_pdf") || !/^image\//.test(file.type)) return file;
    var MAX = 2000;
    var bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
    var scale = Math.min(1, MAX / Math.max(bmp.width, bmp.height));
    if (scale === 1 && file.size <= 1500000 && /^image\/(jpeg|png|webp)$/.test(file.type)) { bmp.close && bmp.close(); return file; }
    var w = Math.round(bmp.width * scale), h = Math.round(bmp.height * scale);
    var canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = h;
    var ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, w, h);   // transparent PNGs get a white page, not black
    ctx.drawImage(bmp, 0, 0, w, h);
    bmp.close && bmp.close();
    var blob = await new Promise(function (r) { canvas.toBlob(r, "image/jpeg", 0.85); });
    if (!blob || (scale === 1 && blob.size >= file.size)) return file;
    return new File([blob], file.name.replace(/\.[^.]+$/, "") + ".jpg", { type: "image/jpeg", lastModified: Date.now() });
  } catch (e) {
    return file;
  }
};
