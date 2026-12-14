/* Dashboard: satu permintaan data, lalu filter komoditas, tanda, urutan, dan fokus grafik diolah di browser. */
(function () {
    "use strict";

    var cfg = document.currentScript.dataset;
    var BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
    var DASAR = "2026-01";   // bulan patokan indeks: semua komoditas 2026 sudah ada di bulan ini
    var q = new URLSearchParams(location.search);
    var state = {
        periode: q.get("periode") || "", pembanding: q.get("pembanding") || "",
        ukuran: q.get("ukuran") === "median" ? "median" : "rata_rata",
        ambang: ["0", "5", "10", "15", "20"].indexOf(q.get("ambang")) !== -1 ? +q.get("ambang") : 10,
        tandai: ["naik", "turun", "semua"].indexOf(q.get("tandai")) !== -1 ? q.get("tandai") : "naik",
        urut: "ubah", arahUrut: -1, fokus: q.get("komoditas") || "",
        batasLonjak: 8, data: null, minta: 0, mintaLonjak: 0
    };

    function $(id) { return document.getElementById(id); }
    function el(tag, teks, kelas) {
        var e = document.createElement(tag);
        if (teks !== undefined && teks !== null) e.textContent = teks;
        if (kelas) e.className = kelas;
        return e;
    }
    function rp(n) { return n === null || n === undefined ? "–" : "Rp " + Math.round(n).toLocaleString("id-ID"); }
    function pct(n) {
        if (n === null || n === undefined) return "–";
        var v = Math.round(n * 10) / 10;
        return (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(1).replace(".", ",") + "%";
    }
    function kelasArah(n) { var v = Math.round((n || 0) * 10) / 10; return v > 0 ? "up" : v < 0 ? "down" : ""; }
    function bln(p) { return p ? BULAN[+p.slice(5) - 1] + " " + p.slice(0, 4) : "–"; }
    function nama(n) { return window.namaKomoditas(n); }
    function warna(v) { return getComputedStyle(document.querySelector(".dash")).getPropertyValue(v).trim(); }
    function namaWilayah(d) { return (d.kabupaten_kota || d.provinsi || "Seluruh Indonesia").replace("Kota. ", "Kota "); }
    function rerata(v) { return v.reduce(function (a, b) { return a + b; }, 0) / v.length; }
    function tengah(v) {
        var s = v.slice().sort(function (a, b) { return a - b; }), m = Math.floor(s.length / 2);
        return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
    }
    function gabung(v) { return state.data.ukuran === "median" ? tengah(v) : rerata(v); }
    function ditandai(p) {
        if (!state.ambang || p === null) return false;
        if (state.tandai === "naik") return p >= state.ambang;
        if (state.tandai === "turun") return p <= -state.ambang;
        return Math.abs(p) >= state.ambang;
    }

    // ---------- ambil data ----------
    function muat() {
        var dk = window.Daerahku.ambil(), id = ++state.minta;
        var p = new URLSearchParams({ ukuran: state.ukuran });
        if (state.periode) p.set("periode", state.periode);
        if (state.pembanding) p.set("pembanding", state.pembanding);
        if (dk) { p.set("provinsi", dk.provinsi); p.set("kabupaten_kota", dk.kabupaten_kota); }
        fetch(cfg.api + "?" + p.toString())
            .then(function (r) { return r.json().then(function (b) { if (!r.ok) throw new Error(b.error || "Gagal memuat data."); return b; }); })
            .then(function (d) {
                if (id !== state.minta) return;
                state.data = d;
                state.periode = d.periode;
                state.batasLonjak = 8;
                $("pesan").hidden = !d.catatan.length;
                $("pesan").textContent = d.catatan.join(" ");
                isiFilter(d);
                gambar();
            })
            .catch(function (e) { if (id === state.minta) { $("pesan").hidden = false; $("pesan").textContent = e.message; } });
    }

    function isiFilter(d) {
        [["periode", d.periode], ["pembanding", d.pembanding]].forEach(function (x) {
            var s = $(x[0]);
            s.replaceChildren();
            d.periode_tersedia.slice().reverse().forEach(function (p) {
                if (x[0] === "pembanding" && p === d.periode) return;
                s.add(new Option(bln(p), p));
            });
            if (x[0] === "pembanding" && !x[1]) s.add(new Option("Tidak ada", ""));
            s.value = x[1] || "";
        });
        [].forEach.call(document.querySelectorAll("[data-ukuran]"), function (b) {
            b.setAttribute("aria-pressed", String(b.dataset.ukuran === d.ukuran));
            b.disabled = !!d.provinsi && b.dataset.ukuran === "median";
            b.title = b.disabled ? "Data daerah hanya punya rata-rata" : "";
        });
    }

    function juara(rows) {
        var berubah = rows.filter(function (k) { return k.perubahan_pct !== null; })
            .sort(function (a, b) { return b.perubahan_pct - a.perubahan_pct; });
        var harga = rows.slice().sort(function (a, b) { return b.nilai - a.nilai; });
        var naik = berubah[0], turun = berubah[berubah.length - 1];
        return {
            tertinggi: harga[0], terendah: harga[harga.length - 1],
            naik: naik && naik.perubahan_pct > 0 ? naik : null,
            turun: turun && turun.perubahan_pct < 0 ? turun : null,
            berubah: berubah
        };
    }

    // ---------- gambar ----------
    function gambar() {
        var d = state.data;
        if (!d) return;
        var rows = d.komoditas, j = juara(rows);
        if (!rows.some(function (k) { return k.nama === state.fokus; })) state.fokus = "";
        $("subjudul").textContent = namaWilayah(d) + " · " + bln(d.periode) + (d.pembanding ? " dibandingkan " + bln(d.pembanding) : "") +
            " · harga " + (d.ukuran === "median" ? "median" : "rata-rata");
        var pilihan = $("komoditas");
        pilihan.replaceChildren(new Option("Semua komoditas", ""));
        rows.map(function (k) { return k.nama; }).sort().forEach(function (n) { pilihan.add(new Option(nama(n), n)); });
        pilihan.value = state.fokus;
        $("ambang").value = state.ambang ? state.tandai + ":" + state.ambang : "0";
        ringkasan(d, j);
        kartu(d, j);
        tabel(d, rows, j);
        grafik(d);
        lonjakan();
        simpanUrl();
        var s = d.status;
        $("status").textContent = "Data sampai " + s.data_terakhir.slice(8) + " " + bln(s.data_terakhir.slice(0, 7)) + " · " +
            s.total_dokumen.toLocaleString("id-ID") + " data harian · " + s.baris_ditolak.toLocaleString("id-ID") + " baris ditolak saat ETL · Sumber: data.go.id";
    }

    function ringkasan(d, j) {
        var naik = j.berubah.filter(function (k) { return k.perubahan_pct > 0; }).length;
        var turun = j.berubah.filter(function (k) { return k.perubahan_pct < 0; }).length;
        var teks;
        if (!j.berubah.length) teks = "Belum ada pembanding untuk pilihan ini.";
        else if (!state.ambang) teks = "Dibanding " + bln(d.pembanding) + ": " + naik + " komoditas naik, " + turun + " turun.";
        else {
            var kena = j.berubah.filter(function (k) { return ditandai(k.perubahan_pct); });
            var sisa = j.berubah.filter(function (k) { return !ditandai(k.perubahan_pct); });
            var kata = state.tandai === "naik" ? "naik" : state.tandai === "turun" ? "turun" : "berubah";
            if (state.tandai === "turun") kena.reverse();
            teks = kena.length
                ? kena.length + " komoditas " + kata + " " + state.ambang + "% atau lebih: " + kena.slice(0, 3).map(function (k) { return nama(k.nama); }).join(", ") + (kena.length > 3 ? ", dan lainnya" : "") + "."
                : "Tidak ada komoditas yang " + kata + " " + state.ambang + "% atau lebih.";
            if (kena.length && sisa.length) teks += " " + sisa.length + " lainnya berubah " + pct(sisa[sisa.length - 1].perubahan_pct) + " s.d. " + pct(sisa[0].perubahan_pct) + ".";
        }
        $("kalimat").textContent = teks;
        $("n-naik").textContent = "▲ " + naik + " naik";
        $("n-turun").textContent = turun + " turun ▼";
        var bar = $("batang-arah");
        bar.replaceChildren();
        [[naik, "--naik"], [j.berubah.length - naik - turun, "--axis"], [turun, "--turun"]].forEach(function (x) {
            if (!x[0]) return;
            var i = el("i");
            i.style.flex = x[0];
            i.style.background = "var(" + x[1] + ")";
            bar.append(i);
        });
    }

    function kartu(d, j) {
        var wadah = $("kartu");
        wadah.replaceChildren();
        [["Harga tertinggi", j.tertinggi, "harga"], ["Harga terendah", j.terendah, "harga"],
         ["Naik terbesar", j.naik, "ubah"], ["Turun terbesar", j.turun, "ubah"]].forEach(function (x) {
            var k = x[1], c = el("div", null, "card kartu");
            c.append(el("div", x[0], "label"));
            if (!k) c.append(el("b", "–"), el("div", "Tidak ada", "t-muted"));
            else if (x[2] === "harga") {
                var ket = el("div", null, "t-muted kecil");
                if (d.pembanding) ket.append(el("span", pct(k.perubahan_pct), kelasArah(k.perubahan_pct)), " vs " + bln(d.pembanding));
                else ket.textContent = "belum ada pembanding";
                c.append(el("b", rp(k.nilai)), el("div", nama(k.nama), "nama"), ket);
            } else c.append(el("b", (k.perubahan_pct > 0 ? "▲ " : "▼ ") + pct(k.perubahan_pct), kelasArah(k.perubahan_pct)), el("div", nama(k.nama), "nama"), el("div", (k.perubahan_pct > 0 ? "naik " : "turun ") + rp(Math.abs(Math.round(k.nilai) - Math.round(k.nilai_pembanding))) + " · " + rp(k.nilai_pembanding) + " → " + rp(k.nilai), "t-muted kecil"));
            wadah.append(c);
        });
    }

    function pilihFokus(n) {
        state.fokus = n;
        state.batasLonjak = 8;
        gambar();
    }

    function tabel(d, rows, j) {
        var daerah = !!d.provinsi;
        var maksHarga = 1;
        rows.forEach(function (k) {
            var s = d.sebaran[k.nama];
            if (s) maksHarga = Math.max(maksHarga, s[s.length - 1][1]);
        });
        var kolom = [
            ["nama", "Komoditas"], ["lalu", d.pembanding ? bln(d.pembanding) : "Pembanding"], ["harga", bln(d.periode)], ["ubah", "Perubahan"],
            ["rentang", daerah ? "vs rata-rata wilayah lain" : "Rentang antarprovinsi"]
        ];
        var nilai = {
            nama: function (k) { return nama(k.nama); },
            lalu: function (k) { return k.nilai_pembanding; },
            harga: function (k) { return k.nilai; },
            ubah: function (k) { return k.perubahan_pct; },
            rentang: function (k) {
                if (daerah) return k.selisih_pct;
                var s = d.sebaran[k.nama];
                return s ? s[s.length - 1][1] / s[0][1] : null;
            }
        };
        var kepala = $("kepala-tabel");
        kepala.replaceChildren();
        kolom.forEach(function (x) {
            var th = el("th"), b = el("button", x[1] + (state.urut === x[0] ? (state.arahUrut < 0 ? " ▼" : " ▲") : " ↕"));
            b.type = "button";
            b.addEventListener("click", function () {
                state.arahUrut = state.urut === x[0] ? -state.arahUrut : (x[0] === "nama" ? 1 : -1);
                state.urut = x[0];
                gambar();
            });
            th.append(b);
            if (x[0] === "rentang" && !daerah) {
                th.title = "Rata-rata provinsi termurah sampai termahal; titik = harga nasional";
                var skala = el("div", null, "skala");
                skala.append(el("span", "Rp 0"), el("span", Math.round(maksHarga / 2000) + " rb"), el("span", Math.round(maksHarga / 1000) + " rb"));
                th.append(skala);
            }
            kepala.append(th);
        });

        var urut = rows.slice().sort(function (a, b) {
            var x = nilai[state.urut](a), y = nilai[state.urut](b);
            if (x === null || x === undefined) return 1;
            if (y === null || y === undefined) return -1;
            return state.arahUrut * (typeof x === "string" ? x.localeCompare(y, "id") : x - y);
        });
        var maksUbah = Math.max.apply(null, rows.map(function (k) { return Math.abs(k.perubahan_pct || 0); }).concat([1]));

        var tbody = $("isi-tabel");
        tbody.replaceChildren();
        urut.forEach(function (k) {
            var tr = el("tr");
            tr.tabIndex = 0;
            var tanda = ditandai(k.perubahan_pct);
            tr.className = (tanda ? "ditandai " : "") + (k.nama === state.fokus ? "dipilih" : "");

            var td = el("td", nama(k.nama));
            [["tertinggi", "Tertinggi"], ["terendah", "Terendah"], ["naik", "▲ 1"], ["turun", "▼ 1"]].forEach(function (x) {
                if (j[x[0]] && j[x[0]].nama === k.nama && rows.length > 1) td.append(el("span", x[1], "label-juara"));
            });
            tr.append(td, el("td", rp(k.nilai_pembanding)), el("td", rp(k.nilai)));

            var ubah = el("td"), isi = el("div", null, "sel-ubah"), jalur = el("div", null, "jalur");
            jalur.append(el("span", null, "nol"));
            if (k.perubahan_pct) {
                var bar = el("i"), lebar = Math.max(2, Math.abs(k.perubahan_pct) / maksUbah * 60);
                bar.style.width = lebar + "px";
                bar.style.left = k.perubahan_pct > 0 ? "50%" : "calc(50% - " + lebar + "px)";
                bar.style.background = k.perubahan_pct > 0 ? "var(--naik)" : "var(--turun)";
                jalur.append(bar);
            }
            isi.append(jalur, el("span", pct(k.perubahan_pct) + (tanda ? " ⚠" : ""), "angka-ubah " + kelasArah(k.perubahan_pct)));
            ubah.append(isi);
            tr.append(ubah);

            var sel = el("td"), s = d.sebaran[k.nama];
            if (daerah) sel.append(el("span", pct(k.selisih_pct), kelasArah(k.selisih_pct)));
            else if (s) {
                var r = el("div", null, "rentang"), garis = el("i"), titik = el("b");
                var lo = s[0], hi = s[s.length - 1];
                garis.style.left = lo[1] / maksHarga * 100 + "%";
                garis.style.width = (hi[1] - lo[1]) / maksHarga * 100 + "%";
                titik.style.left = Math.min(100, k.nilai / maksHarga * 100) + "%";
                r.title = "Termurah " + lo[0] + " " + rp(lo[1]) + " · Termahal " + hi[0] + " " + rp(hi[1]) + " · " + k.n_wilayah + " wilayah melapor · harga mentah " + rp(k.minimum) + " – " + rp(k.maksimum);
                r.append(garis, titik);
                sel.append(r);
            } else sel.textContent = "–";
            tr.append(sel);

            function pilih() {
                pilihFokus(state.fokus === k.nama ? "" : k.nama);
                $("blok-grafik").scrollIntoView({ behavior: "smooth", block: "nearest" });
            }
            tr.addEventListener("click", pilih);
            tr.addEventListener("keydown", function (e) { if (e.key === "Enter") pilih(); });
            tbody.append(tr);
        });
    }

    // ---------- grafik ----------
    function dasarGrafik(judulX, judulY) {
        var grid = warna("--grid");
        return {
            paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { color: warna("--ink2"), size: 11 },
            showlegend: false, hovermode: "closest", separators: ",.", margin: { l: 66, r: 12, t: 12, b: 46 },
            xaxis: { title: { text: judulX, standoff: 8 }, gridcolor: grid, fixedrange: true, zeroline: false },
            yaxis: { title: { text: judulY, standoff: 6 }, gridcolor: grid, fixedrange: true, zeroline: false },
            hoverlabel: { bgcolor: warna("--surface"), bordercolor: warna("--axis"), font: { color: warna("--ink") } }
        };
    }
    var OPSI = { displayModeBar: false, responsive: true };

    function grafik(d) {
        tren(d);
        sebaran(d);
        tautan(d);
    }

    // Satu garis: harga rupiah satu komoditas, atau indeks gabungan semua komoditas.
    function tren(d) {
        var x = [], y = [], info = [], layout, teks, seri = warna("--seri");
        var label = d.ukuran === "median" ? "median" : "rata-rata";
        if (state.fokus) {
            (d.tren[state.fokus] || []).forEach(function (p) { x.push(p[0]); y.push(p[1]); info.push(bln(p[0])); });
            layout = dasarGrafik("Bulan", "Harga " + label + " (Rp)");
            layout.yaxis.tickformat = ",.0f";
            teks = "<b>" + nama(state.fokus) + "</b><br>%{customdata}: Rp %{y:,.0f}<extra></extra>";
        } else {
            var perBulan = {};
            d.komoditas.forEach(function (k) {
                var t = d.tren[k.nama] || [], dasar = t.filter(function (p) { return p[0] === DASAR; })[0];
                if (dasar) t.forEach(function (p) { (perBulan[p[0]] = perBulan[p[0]] || []).push(p[1] / dasar[1] * 100); });
            });
            Object.keys(perBulan).sort().forEach(function (p) {
                x.push(p); y.push(gabung(perBulan[p])); info.push(bln(p) + " · " + perBulan[p].length + " komoditas");
            });
            layout = dasarGrafik("Bulan", "Indeks harga (" + bln(DASAR) + " = 100)");
            layout.shapes = [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: 100, y1: 100, line: { color: warna("--axis"), width: 1, dash: "dot" } }];
            teks = "<b>Semua komoditas (" + label + ")</b><br>%{customdata}<br>Indeks %{y:.0f}<extra></extra>";
        }
        layout.xaxis.type = "date";
        Plotly.react("grafik-kapan", [{
            type: "scatter", mode: "lines+markers", x: x.map(function (p) { return p + "-01"; }), y: y, customdata: info, hovertemplate: teks,
            line: { color: seri, width: 2.5 },
            marker: { color: seri, size: x.map(function (p) { return p === d.periode || p === d.pembanding ? 11 : 4; }) }
        }], layout, OPSI);
    }

    // Titik per provinsi, ditumpuk per rentang nilai: sumbu tegak = jumlah provinsi.
    function sebaran(d) {
        var titik = [], acuan, judulX, format;
        if (state.fokus) {
            var k = d.komoditas.filter(function (a) { return a.nama === state.fokus; })[0];
            titik = (d.sebaran[state.fokus] || []).map(function (s) { return { provinsi: s[0], nilai: s[1], ket: rp(s[1]) }; });
            acuan = k.nilai;
            judulX = "Harga di provinsi, " + bln(d.periode) + " (Rp)";
        } else {
            var per = {};
            d.komoditas.forEach(function (k) {
                var s = d.sebaran[k.nama];
                if (!s || s.length < 3) return;
                var m = rerata(s.map(function (a) { return a[1]; }));
                s.forEach(function (a) { (per[a[0]] = per[a[0]] || []).push(a[1] / m * 100); });
            });
            titik = Object.keys(per).map(function (p) {
                var v = gabung(per[p]);
                return { provinsi: p, nilai: v, ket: "indeks " + Math.round(v) + " · " + per[p].length + " komoditas" };
            });
            acuan = 100;
            judulX = "Indeks harga provinsi, " + bln(d.periode) + " (100 = rata-rata)";
        }
        if (!titik.length) { Plotly.react("grafik-mana", [], dasarGrafik(judulX, "Jumlah provinsi"), OPSI); return; }

        titik.sort(function (a, b) { return a.nilai - b.nilai; });
        var lo = titik[0].nilai, hi = titik[titik.length - 1].nilai, w = (hi - lo) / 24 || 1, tumpuk = {};
        titik.forEach(function (t) {
            var i = Math.min(23, Math.floor((t.nilai - lo) / w));
            tumpuk[i] = (tumpuk[i] || 0) + 1;
            t.x = lo + (i + 0.5) * w;
            t.y = tumpuk[i];
        });
        var tinggi = Math.max.apply(null, titik.map(function (t) { return t.y; }));
        var layout = dasarGrafik(judulX, "Jumlah provinsi");
        layout.yaxis.range = [0, Math.max(6, tinggi + 1.5)];
        if (state.fokus) layout.xaxis.tickformat = ",.0f";
        layout.shapes = [{ type: "line", x0: acuan, x1: acuan, y0: 0, y1: 1, yref: "paper", line: { color: warna("--ink2"), width: 1, dash: "dot" } }];
        layout.annotations = [{ x: acuan, y: 1, yref: "paper", yanchor: "top", xanchor: "left", showarrow: false,
            text: " " + (state.fokus ? namaWilayah(d).replace("Seluruh Indonesia", "nasional") : "rata-rata") }];
        var akhir = titik.length - 1;
        Plotly.react("grafik-mana", [{
            type: "scatter", mode: "markers", x: titik.map(function (t) { return t.x; }), y: titik.map(function (t) { return t.y; }),
            customdata: titik.map(function (t) { return [t.provinsi, t.ket]; }),
            hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]}<extra></extra>",
            marker: {
                size: titik.map(function (t, i) { return t.provinsi === d.provinsi ? 16 : i === 0 || i === akhir ? 14 : 11; }),
                color: titik.map(function (t, i) { return t.provinsi === d.provinsi ? warna("--warning") : i === 0 ? warna("--turun") : i === akhir ? warna("--naik") : warna("--muted"); })
            }
        }], layout, OPSI);
    }

    function tautan(d) {
        var n = state.fokus;
        var banding = new URLSearchParams({ periode: d.periode, level: d.kabupaten_kota ? "kabupaten_kota" : "provinsi" });
        var tren = new URLSearchParams();
        var peta = new URLSearchParams({ bulan: d.periode });
        if (n) { banding.set("komoditas", n); tren.set("komoditas", n); peta.set("komoditas", n); }
        if (d.provinsi) { tren.set("provinsi", d.provinsi); peta.set("provinsi", d.provinsi); }
        if (d.kabupaten_kota) tren.set("kabupaten_kota", d.kabupaten_kota);
        $("ke-banding").href = cfg.compare + "?" + banding.toString();
        $("ke-tren").href = cfg.tren + "?" + tren.toString();
        $("ke-peta").href = cfg.peta + "?" + peta.toString();
        $("ke-peta").hidden = !!n && d.peta.indexOf(n) === -1;
    }

    // Mengikuti Periode, Banding, Komoditas, Tandai, dan (untuk kab/kota) provinsi pilihan.
    function lonjakan() {
        var d = state.data, id = ++state.mintaLonjak, level = $("tingkat").value;
        var arah = state.ambang ? state.tandai : "naik", ambang = state.ambang || 10;
        var kata = arah === "naik" ? "naik" : arah === "turun" ? "turun" : "berubah";
        var judul = "Wilayah yang harganya " + kata + " " + ambang + "% atau lebih";
        var p = new URLSearchParams({ level: level, periode: d.periode, ambang: ambang, arah: arah, batas: state.batasLonjak });
        if (d.pembanding) p.set("pembanding", d.pembanding);
        if (state.fokus) p.set("komoditas", state.fokus);
        if (d.provinsi && level === "kabupaten_kota") p.set("provinsi", d.provinsi);
        var ul = $("wilayah-daftar");
        fetch(cfg.wilayah + "?" + p.toString())
            .then(function (r) { return r.json().then(function (b) { if (!r.ok) throw new Error(b.error || "Gagal memuat."); return b; }); })
            .then(function (b) {
                if (id !== state.mintaLonjak) return;
                $("judul-lonjak").textContent = judul + " (" + b.jumlah.toLocaleString("id-ID") + ")";
                ul.replaceChildren();
                if (!b.items.length) ul.append(el("li", b.pembanding ? "Tidak ada." : "Belum ada bulan pembanding."));
                $("lonjak-semua").hidden = b.items.length >= b.jumlah;
                b.items.forEach(function (x) {
                    var li = el("li"), a = el("a", nama(x.komoditas) + " · " + x.wilayah.replace("Kota. ", "Kota "));
                    a.href = cfg.compare + "?" + new URLSearchParams({ komoditas: x.komoditas, periode: b.periode, level: level }).toString();
                    var kanan = el("span", rp(x.harga_pembanding) + " → " + rp(x.harga) + " ", "num");
                    kanan.append(el("span", "(" + pct(x.perubahan_pct) + ")", kelasArah(x.perubahan_pct)));
                    li.append(a, kanan);
                    ul.append(li);
                });
            })
            .catch(function (e) { if (id === state.mintaLonjak) { $("judul-lonjak").textContent = judul; ul.replaceChildren(el("li", e.message)); } });
    }

    function simpanUrl() {
        var p = new URLSearchParams({ periode: state.data.periode, ukuran: state.ukuran, ambang: state.ambang, tandai: state.tandai });
        if (state.pembanding) p.set("pembanding", state.pembanding);
        if (state.fokus) p.set("komoditas", state.fokus);
        history.replaceState(null, "", "?" + p.toString());
    }

    // ---------- kontrol ----------
    $("periode").addEventListener("change", function (e) { state.periode = e.target.value; state.pembanding = ""; muat(); });
    $("pembanding").addEventListener("change", function (e) { state.pembanding = e.target.value; muat(); });
    $("komoditas").addEventListener("change", function (e) { pilihFokus(e.target.value); });
    $("ambang").addEventListener("change", function (e) {
        var bagian = e.target.value.split(":");
        state.ambang = +(bagian[1] || 0);
        if (bagian[1]) state.tandai = bagian[0];
        state.batasLonjak = 8;
        gambar();
    });
    $("tingkat").addEventListener("change", function () { state.batasLonjak = 8; if (state.data) lonjakan(); });
    $("lonjak-semua").addEventListener("click", function () { state.batasLonjak += 50; lonjakan(); });
    [].forEach.call(document.querySelectorAll("[data-ukuran]"), function (b) {
        b.addEventListener("click", function () { state.ukuran = b.dataset.ukuran; muat(); });
    });
    // Tombol Reset memakai id dk-hapus, jadi daerahku.js juga mengosongkan pilihan daerah.
    $("dk-hapus").addEventListener("click", function () {
        state.periode = ""; state.pembanding = ""; state.ukuran = "rata_rata"; state.ambang = 10; state.tandai = "naik";
        state.urut = "ubah"; state.arahUrut = -1; state.fokus = ""; state.batasLonjak = 8;
        $("tingkat").value = "provinsi";
        muat();
    });
    // Teks bawaan daerahku.js "Pilih provinsi" diganti: kosong di halaman ini berarti nasional.
    new MutationObserver(function () {
        var o = $("dk-provinsi").options[0];
        if (o && o.value === "" && o.text !== "Seluruh Indonesia") o.text = "Seluruh Indonesia";
    }).observe($("dk-provinsi"), { childList: true });

    window.Daerahku.pantau(muat);
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function () { if (state.data) gambar(); });
})();
