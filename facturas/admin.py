# facturas/admin.py
from django.contrib import admin
from .models import Factura, DetalleFactura

admin.site.register(Factura)
admin.site.register(DetalleFactura)