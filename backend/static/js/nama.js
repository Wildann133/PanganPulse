/* Nama komoditas untuk ditampilkan (sama dengan utils/nama.py). Nilai asli tetap dipakai untuk permintaan data. */
window.namaKomoditas = function (nama) {
    "use strict";
    var bagian = String(nama).split("/");
    var rapi = bagian[0].trim().toLowerCase().replace(/(^|\s)(\p{L})/gu, function (m, a, b) { return a + b.toUpperCase(); });
    return rapi + (bagian.length > 1 ? " (data 2025)" : "");
};
