/* Cek Harga: isi otomatis pilihan daerah dari "Daerahku" bila alamat belum menyebut daerah. */
(function () {
    "use strict";
    var select = document.getElementById("wilayah");
    if (!select || !window.Daerahku) return;
    var dk = window.Daerahku.ambil();
    if (!select.value && dk) {
        select.value = dk.kabupaten_kota ? dk.provinsi + "|" + dk.kabupaten_kota : dk.provinsi;
    }
    document.getElementById("form-cek").addEventListener("submit", function () {
        var bagian = select.value.split("|");
        window.Daerahku.simpan({ provinsi: bagian[0], kabupaten_kota: bagian[1] || "" });
    });
})();
