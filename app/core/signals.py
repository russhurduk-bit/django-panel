from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Content, Project, ProjectTheme, Theme


@receiver(post_save, sender=Project)
def ensure_used_content_theme(sender, instance: Project, created, **kwargs):
    """When a Project is created, attach the system 'Used Content' Theme."""
    if not created:
        return
    theme, _ = Theme.all_objects.get_or_create(
        name=Theme.SYSTEM_USED_CONTENT,
        defaults={"is_system": True, "description": "Системная тема. Сюда попадает контент после подтверждения постинга. Не участвует в распределении."},
    )
    if not theme.is_system:
        theme.is_system = True
        theme.save(update_fields=["is_system"])
    ProjectTheme.objects.get_or_create(project=instance, theme=theme)


@receiver(post_save, sender=Content)
def autoname_content(sender, instance: Content, created, **kwargs):
    """Название контента = content_{id}, формируется автоматически."""
    expected = f"content_{instance.pk}"
    if instance.name != expected:
        Content.all_objects.filter(pk=instance.pk).update(name=expected)
