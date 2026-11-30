# Registro de apoyo de inteligencia artificial

Este archivo contiene consultas hechas a la IA durante el desarrollo.

## Registro de consultas

### Construcción del proyecto y guía paso a paso

- **Prompt:**

Necesito que me armes una guía paso a paso para desarrollar la siguiente solución (se adjuntó la descripción de la problemática), explica cada detalle y el por qué del diseño. Elabora la estructura base del proyecto, así como también datos de prueba.

Tengo que desplegar el proyecto en aws, explícame cómo implementarlo con amazon rds (con postgresql)

---
### Arquitectura distribuida en AWS y seguridad

- **Prompt:**

Necesito que me ayudes con el despliegue del proyecto en aws, esta vez tengo que separar el frontend y backend en diferentes instancias. Haz una guía documentando cada paso a seguir, que hacer, por qué y para que sirve.
#### Recomendaciones de seguridad

| #   | Recomendación                                                                                                    | Decisión propuesta                                                                            | Documentación oficial                                                                                                                                                                                                                                                                               |
| --- | ---------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Usar Argon2id como primer hasher de contraseñas                                                                  | Aplicada (`PASSWORD_HASHERS`)                                                                 | [https://docs.djangoproject.com/en/6.1/topics/auth/passwords/](https://docs.djangoproject.com/en/6.1/topics/auth/passwords/) y [https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) |
| 2   | Exigir en el backend una cabecera secreta que solo agrega API Gateway, para que no se pueda saltar el rate limit | Aplicada (`backend/fitlife/middleware.py`)                                                    | [https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-parameter-mapping.html](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-parameter-mapping.html)                                                                                                        |
| 3   | Tokens de acceso cortos, rotación del refresh y lista negra                                                      | Aplicada (`SIMPLE_JWT`)                                                                       | [https://django-rest-framework-simplejwt.readthedocs.io/en/latest/settings.html](https://django-rest-framework-simplejwt.readthedocs.io/en/latest/settings.html)                                                                                                                                    |
| 4   | Conectarse a RDS con `sslmode=verify-full`                                                                       | Aplicada (`DB_SSLMODE`)                                                                       | [https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html)                                                                                                                                        |
| 5   | Desplegar AWS WAF                                                                                                | Descartada: HTTP API no admite asociar WAF directamente y no es obligatorio                   | [https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-vs-rest.html](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-vs-rest.html)                                                                                                                            |
| 6   | Agregar `Cross-Origin-Embedder-Policy` (alerta de ZAP)                                                           | Descartada por ahora: bloquearía los recursos de S3 que no envían la cabecera correspondiente | [https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy)                                                                                                |
