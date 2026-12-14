/* Perbandingan Wilayah: sorot baris "Daerahku" dan ringkas posisinya. Angka dibaca dari tabel yang sudah dirender server. */
(function () {
    "use strict";

    var p = document.getElementById("pilihan").dataset;
    var box = document.getElementById("daerah-posisi");
    var rows = [].slice.call(document.querySelectorAll("#peringkat tbody tr"));
    if (!box) return;

    function perKab() { return p.level === "kabupaten_kota"; }
    function teks(tag, isi, cls) {
        var e = document.createElement(tag);
        e.textContent = isi;
        if (cls) e.className = cls;
        return e;
    }
    function tautan(label, url, params) {
        var a = teks("a", label, "kembali");
        a.href = url + "?" + new URLSearchParams(params).toString();
        return a;
    }

    // Harga besar, lalu selisih dan urutannya dalam bahasa sehari-hari.
    function kartuPosisi(r, tujuan) {
        var selisih = Number(r.dataset.selisih), bulat = Math.round(Math.abs(selisih));
        var jenis = perKab() ? "kabupaten/kota" : "provinsi";
        var lebihMurah = rows.filter(function (x) { return Number(x.dataset.selisih) < selisih; }).length;
        var urutan;
        if (selisih >= 0) {
            urutan = r.dataset.peringkat === "1" ? "Paling mahal di antara " + rows.length + " " + jenis
                : "Termahal nomor " + r.dataset.peringkat + " dari " + rows.length + " " + jenis;
        } else {
            urutan = lebihMurah === 0 ? "Paling murah di antara " + rows.length + " " + jenis
                : "Termurah nomor " + (lebihMurah + 1) + " dari " + rows.length + " " + jenis;
        }
        tujuan.appendChild(teks("p", p.nama + " di " + r.dataset.wilayah, "text-sm t-ink2"));
        tujuan.appendChild(teks("p", r.dataset.harga, "t-h1 num"));
        tujuan.appendChild(teks("p", bulat === 0 ? "Sama dengan harga rata-rata" :
            "Rp " + bulat.toLocaleString("id-ID") + (selisih > 0 ? " lebih mahal" : " lebih murah") + " dari rata-rata",
            "t-card-title " + (bulat === 0 ? "" : selisih > 0 ? "up" : "down")));
        tujuan.appendChild(teks("p", urutan, "text-sm t-ink2"));
    }

    function rupiah(n) { return "Rp" + Math.round(n).toLocaleString("id-ID"); }

    function persen(n) { return Math.abs(n).toLocaleString("id-ID", { maximumFractionDigits: 1 }) + "%"; }
    function angka(judul, isi) {
        var kotak = document.createElement("div");
        kotak.appendChild(teks("p", judul, "label"));
        kotak.appendChild(teks("p", isi, "t-card-title num"));
        return kotak;
    }

    // "Wajar atau tidak" untuk daerah pengguna (dari data gold): harga, satu kalimat, lalu angka berkolom.
    function vonis(h) {
        var d = h.data, isi = document.createDocumentFragment();
        var kab = h.kabupaten_kota.replace("Kota. ", "Kota ");
        var pembanding = kab ? h.provinsi : "nasional";
        isi.appendChild(teks("p", p.nama + " di " + (kab || h.provinsi), "text-sm t-ink2"));

        var atas = teks("div", "", "flex flex-wrap items-center gap-3 mt-1");
        atas.appendChild(teks("span", rupiah(d.harga), "t-h1 num"));
        atas.appendChild(teks("span", d.label.charAt(0).toUpperCase() + d.label.slice(1), "badge badge-" + d.label));
        if (d.naik_tajam) atas.appendChild(teks("span", "Naik tajam", "badge badge-mahal"));
        isi.appendChild(atas);

        isi.appendChild(teks("p", Math.abs(d.selisih_pct) < 0.05 ? "Sama dengan harga tengah " + pembanding
            : persen(d.selisih_pct) + (d.selisih_pct > 0 ? " di atas" : " di bawah") + " harga tengah " + pembanding, "mt-1"));

        var kolom = teks("div", "", "grid grid-cols-2 sm:grid-cols-3 gap-4 mt-4");
        kolom.appendChild(angka("Harga tengah " + (kab ? "provinsi" : "nasional"), rupiah(d.median_pembanding)));
        kolom.appendChild(angka("Rata-rata 3 bulan", rupiah(d.rata3)));
        if (d.bulan_naik >= 2) kolom.appendChild(angka("Tren", "Naik " + d.bulan_naik + " bulan"));
        else if (d.bulan_turun >= 2) kolom.appendChild(angka("Tren", "Turun " + d.bulan_turun + " bulan"));
        else if (d.perubahan_pct !== null) kolom.appendChild(angka("Dari bulan lalu",
            (d.perubahan_pct > 0 ? "+" : d.perubahan_pct < 0 ? "−" : "") + persen(d.perubahan_pct)));
        isi.appendChild(kolom);

        // Grafik penentu wajar atau tidak: harga daerah terhadap rata-rata dan median keseluruhan.
        isi.appendChild(teks("p", "Harga daerahmu dibanding seluruh Indonesia", "label mt-5"));
        var grafik = teks("div", "", "mt-1");
        grafik.id = "grafik-wajar";
        grafik.style.height = "18rem";
        grafik.setAttribute("role", "img");
        grafik.setAttribute("aria-label", "Garis harga daerahmu, rata-rata nasional, dan median nasional per bulan");
        isi.appendChild(grafik);

        var catatan = [];
        if (!h.lengkap) catatan.push("Bulan ini belum lengkap.");
        if (h.cakupan_tipis) catatan.push("Hanya " + d.n_kabkota + " kabupaten/kota yang melapor.");
        if (catatan.length) isi.appendChild(teks("p", catatan.join(" "), "text-xs t-muted mt-3"));

        var arti = teks("details", "", "mt-3 text-sm t-ink2");
        arti.appendChild(teks("summary", "Apa arti " + d.label + "?", "cursor-pointer"));
        arti.appendChild(teks("p", "Wajar bila selisihnya paling banyak 10% dari harga tengah. Harga tengah: setengah wilayah lebih murah, setengahnya lebih mahal. Batas ini pilihan tim, bukan harga resmi.", "mt-1"));
        isi.appendChild(arti);
        return isi;
    }

    function gambarGrafik(h) {
        var box = document.getElementById("grafik-wajar");
        if (!box || !window.Plotly) return;
        var css = getComputedStyle(document.documentElement);
        function warna(n) { return css.getPropertyValue(n).trim(); }
        var x = h.riwayat.map(function (r) { return r.periode; });
        function garis(nama, kolom, gaya) {
            return { type: "scatter", mode: "lines", name: nama, x: x,
                y: h.riwayat.map(function (r) { return r[kolom]; }), line: gaya,
                hovertemplate: "Rp %{y:,.0f}" };
        }
        var seri = [
            garis("Daerahmu", "harga", { color: warna("--seri"), width: 3 }),
            garis("Rata-rata nasional", "rata_nasional", { color: warna("--naik"), width: 1.5, dash: "dash" }),
            garis("Median nasional", "median_nasional", { color: warna("--muted"), width: 1.5, dash: "dot" })
        ];
        // label kabupaten/kota ditentukan terhadap median provinsinya
        if (h.kabupaten_kota) seri.push(garis("Median provinsi", "median_pembanding", { color: warna("--turun"), width: 1.5 }));
        window.Plotly.newPlot(box, seri, {
            paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", separators: ",.",
            font: { family: "Inter, system-ui, sans-serif", size: 12, color: warna("--ink2") },
            margin: { t: 8, r: 8, b: 30, l: 62 }, hovermode: "x unified",
            legend: { orientation: "h", y: -0.18 },
            xaxis: { type: "date", tickformat: "%b %y", hoverformat: "%b %Y", gridcolor: warna("--grid") },
            yaxis: { tickprefix: "Rp ", tickformat: ",.0f", gridcolor: warna("--grid") }
        }, { responsive: true, displayModeBar: false });
    }

    // Kartu lama tampil dulu; diganti vonis bila data gold tersedia (bila belum, kartu lama tetap ada).
    var urutanMuat = 0;
    function muatVonis(dk, ringkas) {
        var nomor = ++urutanMuat;
        var wilayah = dk.provinsi + (dk.kabupaten_kota ? "|" + dk.kabupaten_kota : "");
        var q = new URLSearchParams({ komoditas: p.komoditas, wilayah: wilayah, periode: p.periode });
        fetch(p.api + "?" + q.toString())
            .then(function (r) { return r.ok ? r.json() : null; })
            .then(function (h) {
                if (h && h.tersedia && nomor === urutanMuat) { ringkas.replaceChildren(vonis(h)); gambarGrafik(h); }
            })
            .catch(function () { /* kartu lama tetap dipakai */ });
    }

    // Sebaran semua wilayah: sorot daerah terpilih, tandai 20% termahal, klik batang untuk memilih.
    function gambarSebaran(dk) {
        var el = document.getElementById("grafik-sebaran");
        if (!el || !window.Plotly || !rows.length) return;
        var css = getComputedStyle(document.documentElement);
        function warna(n) { return css.getPropertyValue(n).trim(); }
        var urut = rows.slice().sort(function (a, b) { return a.dataset.nilai - b.dataset.nilai; });
        var y = urut.map(function (r) { return Number(r.dataset.nilai); });
        var n = y.length, median = (y[Math.floor((n - 1) / 2)] + y[Math.ceil((n - 1) / 2)]) / 2;
        var mulaiMahal = Math.floor(n * 0.8);
        function terpilih(r) {
            if (!dk) return false;
            if (!perKab()) return r.dataset.wilayah === dk.provinsi;
            return r.dataset.provinsi === dk.provinsi && r.dataset.wilayah === dk.kabupaten_kota;
        }
        var penanda = [];
        urut.forEach(function (r, i) {
            if (terpilih(r)) penanda.push({ x: i, y: y[i], text: r.dataset.wilayah + "<br>" + r.dataset.harga,
                showarrow: true, arrowcolor: warna("--ink2"), ax: 0, ay: -40 });
        });
        window.Plotly.react(el, [{
            type: "bar", x: y.map(function (_, i) { return i; }), y: y,
            customdata: urut.map(function (r) { return r.dataset.wilayah; }),
            marker: { color: urut.map(function (r, i) {
                return terpilih(r) ? warna("--seri") : i >= mulaiMahal ? warna("--naik") : warna("--muted");
            }), opacity: urut.map(function (r) { return !dk || terpilih(r) ? 1 : 0.45; }) },
            hovertemplate: "%{customdata}<br>Rp %{y:,.0f}<extra></extra>"
        }], {
            paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", separators: ",.", bargap: 0.15,
            font: { family: "Inter, system-ui, sans-serif", size: 12, color: warna("--ink2") },
            margin: { t: 30, r: 8, b: 30, l: 62 }, annotations: penanda,
            xaxis: { showticklabels: false, title: { text: "Termurah ke termahal" } },
            yaxis: { tickprefix: "Rp ", tickformat: ",.0f", gridcolor: warna("--grid") },
            shapes: [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: median, y1: median,
                line: { color: warna("--ink2"), width: 1, dash: "dot" } }]
        }, { responsive: true, displayModeBar: false });
        if (!el.dataset.klik) {
            el.dataset.klik = "1";
            el.on("plotly_click", function (ev) {
                var nama = ev.points[0].customdata;
                var r = rows.filter(function (x) { return x.dataset.wilayah === nama; })[0];
                window.Daerahku.pilih(perKab() ? { provinsi: r.dataset.provinsi, kabupaten_kota: nama }
                    : { provinsi: nama, kabupaten_kota: "" });
            });
        }
    }

    window.Daerahku.pantau(function (dk) {
        urutanMuat++;
        gambarSebaran(dk);
        box.replaceChildren();
        rows.forEach(function (r) { r.classList.remove("baris-daerahku"); });
        if (!dk) {
            box.appendChild(teks("p", "Pilih daerahmu untuk melihat posisinya di antara wilayah lain.", "text-sm t-ink2"));
            return;
        }
        var milik = rows.filter(function (r) {
            if (r.dataset.provinsi !== dk.provinsi) return false;
            return !perKab() || !dk.kabupaten_kota || r.dataset.wilayah === dk.kabupaten_kota;
        });
        milik.forEach(function (r) { r.classList.add("baris-daerahku"); });

        var ringkas = document.createElement("div");
        box.appendChild(ringkas);
        if (!milik.length) {
            ringkas.appendChild(teks("p", "Daerahmu tidak punya data untuk pilihan ini.", "text-sm t-ink2"));
        } else if (perKab() && !dk.kabupaten_kota) {
            ringkas.appendChild(teks("p", milik.length + " kabupaten/kota di " + dk.provinsi +
                " disorot di tabel. Pilih satu kabupaten/kota untuk melihat peringkatnya.", "text-sm t-ink2"));
        } else {
            kartuPosisi(milik[0], ringkas);
        }

        muatVonis(dk, ringkas);

        var links = document.createElement("p");
        links.className = "flex flex-wrap gap-4 mt-2";
        links.appendChild(tautan("Lihat di peta →", p.peta, { komoditas: p.komoditas, bulan: p.periode, provinsi: dk.provinsi }));
        if (dk.kabupaten_kota) {
            links.appendChild(tautan("Lihat tren harian →", p.tren, { komoditas: p.komoditas, provinsi: dk.provinsi, kabupaten_kota: dk.kabupaten_kota }));
        }
        box.appendChild(links);
    });
})();
