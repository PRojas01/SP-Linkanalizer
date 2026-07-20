# Contrato del informe

El informe debe contener:

- La evidencia se guarda antes y fuera del informe: `raw_text`, `normalized_text`, completitud, motivo de truncamiento, método de extracción y `content_hash` SHA-256 para la publicación y cada comentario.
- `summary`: conclusión ejecutiva.
- `publication_context`: contexto de la publicación y conversación provocada.
- `metrics`: reacciones, comentarios, compartidos y desglose visible; usar `null` si no está disponible.
- `sample`: cantidad analizada y método de selección.
- `sentiment`: positivo, neutral y negativo con cantidades y porcentajes.
- `themes`: nombre, menciones, porcentaje y explicación.
- `fact_check`: metodología, afirmaciones, veredicto, confianza, explicación y fuentes directas.
- `risks`: riesgos observados, sin exagerar inferencias.
- `recommendations`: acciones priorizadas y medibles.
- `limitations`: cobertura, sesgos y datos no visibles.

Los porcentajes de sentimiento se calculan sobre comentarios clasificados y deben sumar aproximadamente 100%.
