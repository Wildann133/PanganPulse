/* "Daerahku": pilihan provinsi/kabupaten yang dipakai bersama Ringkasan, Perbandingan Wilayah, dan Peta.
   window.Daerahku.ambil()  -> {provinsi, kabupaten_kota} atau null
   window.Daerahku.pantau(f) -> f dipanggil sekarang dan setiap pilihan berubah */
(function () {
    "use strict";

    var KUNCI = "pp_daerah";
    var pendengar = [];
    var pilihan = baca();

    function baca() {
        try {
            var d = JSON.parse(localStorage.getItem(KUNCI));
            return d && typeof d.provinsi === "string" ? { provinsi: d.provinsi, kabupaten_kota: String(d.kabupaten_kota || "") } : null;
        } catch (e) { return null; }
    }
    function simpan(d) {
        pilihan = d;
        try {
            if (d) localStorage.setItem(KUNCI, JSON.stringify(d));
            else localStorage.removeItem(KUNCI);
        } catch (e) { /* mode privat: pilihan berlaku untuk halaman ini saja */ }
        pendengar.forEach(function (f) { f(pilihan); });
    }

    window.Daerahku = {
        ambil: function () { return pilihan; },
        pilih: simpan,
        pantau: function (f) { pendengar.push(f); f(pilihan); }
    };

    var kotak = document.getElementById("daerahku");
    if (!kotak) return;
    var selProv = document.getElementById("dk-provinsi");
    var selKab = document.getElementById("dk-kabupaten");

    function isi(select, nilai, kosong) {
        select.replaceChildren(new Option(kosong, ""));
        nilai.forEach(function (v) { select.add(new Option(v.replace("Kota. ", "Kota "), v)); });
    }

    fetch(kotak.dataset.api)
        .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
        .then(function (body) {
            var daerah = body.daerah;
            function tampil() {
                selProv.value = pilihan ? pilihan.provinsi : "";
                isi(selKab, daerah[selProv.value] || [], "Seluruh provinsi");
                selKab.value = pilihan ? pilihan.kabupaten_kota : "";
                selKab.disabled = !selProv.value;
            }
            isi(selProv, Object.keys(daerah), "Pilih provinsi");
            tampil();
            pendengar.push(function () { tampil(); });
            kotak.hidden = false;
            selProv.addEventListener("change", function () {
                simpan(selProv.value ? { provinsi: selProv.value, kabupaten_kota: "" } : null);
                tampil();
            });
            selKab.addEventListener("change", function () {
                simpan({ provinsi: selProv.value, kabupaten_kota: selKab.value });
            });
            document.getElementById("dk-hapus").addEventListener("click", function () { simpan(null); tampil(); });
        })
        .catch(function () { /* tanpa data wilayah, pemilih tetap disembunyikan */ });
})();
