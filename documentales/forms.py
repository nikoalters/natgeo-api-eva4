from django import forms
from .models import Documental, Resena


class DocumentalForm(forms.ModelForm):
    # Adaptado de PeliculaForm del profesor.
    class Meta:
        model = Documental
        fields = ['titulo', 'tema', 'clasificacion', 'duracion', 'anio',
                  'sinopsis', 'disponibilidad', 'imagen']
        widgets = {
            'sinopsis': forms.Textarea(attrs={'rows': 4}),
        }

    def clean_duracion(self):
        duracion = self.cleaned_data['duracion']
        if duracion <= 0:
            raise forms.ValidationError('La duración debe ser mayor que 0.')
        return duracion


class ResenaForm(forms.ModelForm):
    class Meta:
        model = Resena
        fields = ['puntuacion', 'destacado', 'comentario']
        labels = {'puntuacion': 'Puntuación'}
        widgets = {
            'comentario': forms.Textarea(attrs={
                'rows': 3, 'maxlength': '300',
                'placeholder': '¿Qué aprendiste con este documental?'}),
        }
