from django.apps import AppConfig


class PredictionsConfig(AppConfig):
    """
    Configuração do app `predictions`: os parâmetros configuráveis do motor
    de previsão (`PredictionSettings`), o histórico de previsões feitas
    (`PredictionLog`, usado para medir a precisão do modelo ao longo do
    tempo) e a infraestrutura de calibração/versionamento. A matemática do
    motor em si (Poisson, matriz de placares, geração de mercados) vive em
    `engine.py`, sem depender do Django ORM.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.predictions"
    label = "predictions"
    verbose_name = "Motor de Previsão"
