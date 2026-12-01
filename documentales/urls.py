from django.urls import path
from . import views

urlpatterns = [
    path('', views.lista_documentales, name='documentales_lista'),
    path('<int:id>/', views.detalle_documental, name='documental_detalle'),
    path('agregar/', views.agregar_documental, name='documental_agregar'),
    path('editar/<int:id>/', views.editar_documental, name='documental_editar'),
    path('eliminar/<int:id>/', views.eliminar_documental, name='documental_eliminar'),
]
