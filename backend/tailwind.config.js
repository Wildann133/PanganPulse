/** Konfigurasi Tailwind untuk membuat static/css/tailwind.css (lihat README, bagian "Gaya tampilan"). */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./apps/**/templates/**/*.html",
    "./static/js/**/*.js",
  ],
  theme: { extend: {} },
  plugins: [],
};
