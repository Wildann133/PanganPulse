from django import template

from utils.nama import nama_daerah

from .. import services

register = template.Library()
register.filter("rp", services.rupiah)
register.filter("daerah", nama_daerah)
register.filter("periode", services.nama_periode)


@register.filter
def persen_tanda(nilai):
    if nilai is None:
        return "–"
    tanda = "+" if nilai > 0 else "−" if nilai < 0 else ""
    return tanda + services.persen(nilai)
