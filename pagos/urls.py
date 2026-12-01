from django.urls import path

from . import views

urlpatterns = [
    path('', views.suscripcion, name='suscripcion'),
    path('pagar/', views.pagar, name='webpay_pagar'),
    path('webpay/ir/<str:token>/', views.ir_a_webpay, name='webpay_ir'),
    path('webpay/retorno/', views.retorno, name='webpay_retorno'),
]
