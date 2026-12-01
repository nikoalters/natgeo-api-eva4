from django import forms
from online.models import Usuario, Preguntas, Respuesta

class RegisterForm(forms.ModelForm):
    password = forms.CharField(
        label='',
        widget=forms.PasswordInput(attrs={'placeholder': 'Contraseña'})
    )
    password_2 = forms.CharField(
        label='',
        widget=forms.PasswordInput(attrs={'placeholder': 'Confirmar contraseña'})
    )

    class Meta:
        model = Usuario
        fields = ['usuario', 'correo', 'rut', 'perfil', 'tema_favorito']
        widgets = {
            'correo': forms.EmailInput(attrs={'placeholder': 'Ingrese su correo'}),
            'usuario': forms.TextInput(attrs={'placeholder': 'Ingrese su usuario'}),
            'rut': forms.TextInput(attrs={'placeholder': 'Ingrese su rut'})
        }

    def clean_correo(self):
        correo = self.cleaned_data.get('correo')
        if Usuario.objects.filter(correo=correo).exists():
            raise forms.ValidationError("El correo ya está en uso")
        return correo

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_2 = cleaned_data.get("password_2")
        usuario = cleaned_data.get("usuario")

        if usuario and len(usuario) > 20:
            self.add_error("usuario", "El nombre de usuario es demasiado largo!")
        if not usuario:
            self.add_error("usuario", "Debe ingresar un nombre de usuario!")
        if password and len(password) < 8:
            self.add_error("password", "La contraseña debe ser mayor a 8 dígitos")
        if password and password_2 and password != password_2:
            self.add_error("password_2", "Las contraseñas no coinciden")
        return cleaned_data

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.set_password(self.cleaned_data["password"])
        if commit:
            usuario.save()
        return usuario

class PerfilForm(forms.ModelForm):
    # El cliente puede cambiar su perfil National Geographic cuando quiera
    class Meta:
        model = Usuario
        fields = ['perfil', 'tema_favorito']

class LoginForm(forms.Form):
    Usuario = forms.CharField(
        label='',
        max_length=63,
        widget=forms.TextInput(attrs={'placeholder': 'Ingrese su usuario'})
    )
    password = forms.CharField(
        label='',
        max_length=63,
        widget=forms.PasswordInput(attrs={'placeholder': 'Ingrese su contraseña'})
    )
    remember_me = forms.BooleanField(
        label='Recordar contraseña',
        required=False
    )

class PreguntasForm(forms.ModelForm):
    class Meta:
        model = Preguntas
        # El cliente elige Prioridad y Categoria. El Estado NO está aquí,
        # así el cliente no puede elegirlo ni cambiarlo.
        fields = ['Titulo', 'Pregunta', 'Documental', 'Prioridad', 'Categoria', 'Usuario', 'Fecha_creacion']
        labels = {
            'Categoria': 'Categoría',
            'Documental': 'Documental relacionado (opcional)',
        }
        widgets = {
            'Titulo': forms.TextInput(attrs={'placeholder': 'Ej: ¿Cuándo estará disponible Free Solo?'}),
            'Pregunta': forms.Textarea(attrs={'placeholder': 'Cuéntanos tu consulta sobre documentales, contenido educativo o acceso...'}),
            'Usuario': forms.HiddenInput(),
            'Fecha_creacion': forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # En las consultas nuevas solo se ofrecen las categorías de National Geographic
        self.fields['Categoria'].choices = Preguntas.CATEGORIAS_NATGEO
        self.fields['Documental'].empty_label = 'Ninguno (consulta general)'

class ModificarPreguntaForm(PreguntasForm):
    # Formulario del administrador: igual al anterior, pero agrega el Estado.
    class Meta(PreguntasForm.Meta):
        fields = ['Titulo', 'Pregunta', 'Documental', 'Estado', 'Prioridad', 'Categoria', 'Usuario', 'Fecha_creacion']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El administrador ve todas las categorías, incluidas las antiguas
        self.fields['Categoria'].choices = Preguntas.CATEGORIA_OPCIONES

class RespuestaForm(forms.ModelForm):
    class Meta:
        model = Respuesta
        fields = ['Respuesta', 'id_Pregunta', 'Usuario', 'FechaHora']
        widgets = {
            'Respuesta': forms.Textarea(
                attrs={'placeholder': 'Enviar mensaje...', 'maxlength': '200', 'rows': 3}),
            'id_Pregunta': forms.HiddenInput(),
            'Usuario': forms.HiddenInput(),
            'FechaHora': forms.HiddenInput(),
        }