from openai import OpenAI
from django.conf import settings

# Categorías de National Geographic (mismos valores que Preguntas.CATEGORIAS_NATGEO)
CATEGORIAS = ['contenido', 'educativo', 'acceso_digital', 'otros']

# Modo local (sin API pagada): se clasifica contando palabras clave.
PALABRAS_CLAVE = {
    'acceso_digital': ['acceso', 'cuenta', 'contraseña', 'clave', 'ingresar', 'sesión',
                       'suscripción', 'pago', 'cobro', 'app', 'aplicación', 'carga',
                       'reproduce', 'reproducir', 'error', 'internet', 'conexión', 'región'],
    'educativo': ['educativo', 'educación', 'colegio', 'escuela', 'clase', 'profesor',
                  'alumno', 'estudiante', 'material', 'guía', 'aprender', 'proyecto'],
    'contenido': ['documental', 'documentales', 'serie', 'episodio', 'capítulo', 'disponible',
                  'disponibilidad', 'estreno', 'subtítulos', 'audio', 'idioma',
                  'expedición', 'catálogo', 'naturaleza', 'ciencia', 'océano'],
}

# Respuestas automáticas locales, una por categoría.
RESPUESTAS_LOCALES = {
    'contenido': (
        "Gracias por tu consulta sobre nuestros documentales.\n"
        "Revisa la ficha del documental en el Catálogo: allí verás su disponibilidad, "
        "clasificación y duración. Si aparece como 'Próximamente' o 'No disponible', "
        "crea una consulta desde la ficha y un agente te informará las fechas."
    ),
    'educativo': (
        "¡Qué bueno que uses National Geographic para aprender!\n"
        "Nuestros documentales de ciencia y naturaleza pueden usarse en clases. "
        "Indícanos el nivel educativo y el tema que necesitas, y un agente te "
        "recomendará títulos y material de apoyo."
    ),
    'acceso_digital': (
        "Sentimos el problema de acceso.\n"
        "1. Cierra sesión y vuelve a ingresar.\n"
        "2. Revisa tu conexión a internet y actualiza la aplicación o el navegador.\n"
        "3. Si el video no carga, prueba otro dispositivo.\n"
        "Si continúa, crea una consulta con la categoría 'Acceso digital'."
    ),
    'otros': (
        "Gracias por contactar al centro de atención National Geographic.\n"
        "Describe tu consulta con el mayor detalle posible y, si trata de un "
        "documental, créala desde su ficha para que el agente la vea directamente."
    ),
}


def clasificar_local(texto):
    """Devuelve la categoría con más palabras clave encontradas en el texto."""
    texto = (texto or '').lower()
    mejor_categoria, mejor_puntaje = 'otros', 0
    for categoria, palabras in PALABRAS_CLAVE.items():
        puntaje = sum(1 for palabra in palabras if palabra in texto)
        if puntaje > mejor_puntaje:
            mejor_categoria, mejor_puntaje = categoria, puntaje
    return mejor_categoria


class AsistenteIA:
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY

    def _client(self):
        if not self.api_key:
            raise RuntimeError("La variable de entorno OPENAI_API_KEY no está configurada.")
        return OpenAI(api_key=self.api_key)

    def generar_respuesta_automatica(self, pregunta, historial_contexto=""):
        """
        Genera una respuesta automática.
        Sin OPENAI_API_KEY (o si la API falla) usa las respuestas locales.
        """
        if not self.api_key:
            return RESPUESTAS_LOCALES[clasificar_local(pregunta)]

        try:
            prompt = f"""
            Eres un agente del centro de atención de National Geographic.
            Atiendes consultas sobre documentales de ciencia, naturaleza y exploración,
            contenido educativo y problemas de acceso a los servicios digitales.

            Contexto del historial: {historial_contexto}

            Pregunta del usuario: {pregunta}

            Responde de forma útil, breve y amable.
            """
            response = self._client().chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "Eres un agente de atención de National Geographic."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
                temperature=0.7
            )
            return (response.choices[0].message.content or "").strip()
        except Exception:
            return RESPUESTAS_LOCALES[clasificar_local(pregunta)]

    def clasificar_pregunta(self, pregunta):
        """
        Clasifica la pregunta en una de las CATEGORIAS.
        Sin OPENAI_API_KEY (o si la API falla) usa palabras clave.
        """
        if not self.api_key:
            return clasificar_local(pregunta)

        try:
            prompt = f"""
            Clasifica la siguiente consulta en una de estas categorías: {', '.join(CATEGORIAS)}

            Consulta: {pregunta}

            Responde solo con la categoría.
            """
            response = self._client().chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=50,
                temperature=0.3
            )
            categoria = (response.choices[0].message.content or "").strip().lower()
            return categoria if categoria in CATEGORIAS else clasificar_local(pregunta)
        except Exception:
            return clasificar_local(pregunta)
