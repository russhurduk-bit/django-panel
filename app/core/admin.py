from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import User
from django.http import HttpResponseRedirect
from django.urls import reverse

from .models import (
    Account,
    Client,
    ClientContact,
    Content,
    ContentCalendar,
    Creator,
    CreatorProject,
    Device,
    Distribution,
    Project,
    ProjectTheme,
    Proxy,
    Theme,
)

admin.site.site_header = "Внутренняя БД"
admin.site.site_title = "Внутренняя БД"
admin.site.index_title = "Управление данными"


admin.site.unregister(User)


def yesno(field_name, label):
    @admin.display(description=label, ordering=field_name)
    def _display(self, obj):
        return "Да" if getattr(obj, field_name) else "Нет"
    return _display


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "is_active_yn", "is_staff_yn")
    list_filter = ("is_active", "is_staff", "is_superuser", "groups")
    actions = ["archive_users", "restore_users"]

    is_active_yn = yesno("is_active", "Активен")
    is_staff_yn = yesno("is_staff", "Сотрудник")

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    @admin.action(description="Архивировать (отключить доступ)")
    def archive_users(self, request, queryset):
        updated = queryset.exclude(pk=request.user.pk).update(is_active=False)
        self.message_user(request, f"Архивировано пользователей: {updated}")

    @admin.action(description="Восстановить (вернуть доступ)")
    def restore_users(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"Восстановлено пользователей: {updated}")


class ArchivableAdmin(admin.ModelAdmin):
    actions = ["archive", "unarchive"]
    list_filter = ("archived",)

    archived_yn = yesno("archived", "В архиве")

    def get_queryset(self, request):
        return self.model.all_objects.all()

    @admin.action(description="Архивировать выбранное")
    def archive(self, request, queryset):
        queryset.update(archived=True)

    @admin.action(description="Разархивировать выбранное")
    def unarchive(self, request, queryset):
        queryset.update(archived=False)


class ClientContactInline(admin.TabularInline):
    model = ClientContact
    extra = 1


@admin.register(Client)
class ClientAdmin(ArchivableAdmin):
    list_display = ("id", "name", "archived_yn", "created_at")
    search_fields = ("name", "contacts__value")
    inlines = [ClientContactInline]


class CreatorProjectInline(admin.TabularInline):
    model = CreatorProject
    extra = 0
    autocomplete_fields = ("creator", "project")
    verbose_name = "Креатор в проекте"
    verbose_name_plural = "Креаторы в проекте"


@admin.register(Project)
class ProjectAdmin(ArchivableAdmin):
    list_display = ("id", "name", "client", "timezone", "creators_count", "archived_yn", "created_at")
    list_filter = ("archived", "client", "timezone")
    search_fields = ("name", "client__name")
    autocomplete_fields = ("client",)
    list_select_related = ("client",)
    inlines = [CreatorProjectInline]

    @admin.display(description="Креаторов")
    def creators_count(self, obj):
        return obj.creators.count()


@admin.register(Creator)
class CreatorAdmin(ArchivableAdmin):
    list_display = ("id", "name", "tg", "email", "status", "projects_count", "archived_yn", "created_at")
    list_filter = ("status", "archived")
    search_fields = ("name", "tg", "email")
    inlines = [CreatorProjectInline]

    @admin.display(description="Проектов")
    def projects_count(self, obj):
        return obj.projects.count()


class ProjectThemeInline(admin.TabularInline):
    model = ProjectTheme
    extra = 0
    autocomplete_fields = ("project",)


@admin.register(Theme)
class ThemeAdmin(ArchivableAdmin):
    list_display = ("id", "name", "is_system_yn", "created_by", "archived_yn")
    list_filter = ("archived", "is_system", "created_by")
    search_fields = ("name", "created_by__name", "created_by__tg")
    autocomplete_fields = ("created_by",)
    list_select_related = ("created_by",)
    inlines = [ProjectThemeInline]

    is_system_yn = yesno("is_system", "Системная")

    def has_delete_permission(self, request, obj=None):
        if obj and obj.is_system:
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Proxy)
class ProxyAdmin(ArchivableAdmin):
    list_display = ("id", "host", "port", "geo_country", "status", "checked_at")
    list_filter = ("status", "geo_country", "archived")
    search_fields = ("host", "geo_country", "geo_city")


@admin.register(Device)
class DeviceAdmin(ArchivableAdmin):
    list_display = ("id", "adb_id", "model", "ip", "project", "proxy", "status", "archived_yn")
    list_filter = ("status", "project", "archived")
    search_fields = ("adb_id", "mac", "ip", "display_name", "model")
    autocomplete_fields = ("project", "proxy")
    list_select_related = ("project", "proxy")


@admin.register(Account)
class AccountAdmin(ArchivableAdmin):
    list_display = ("id", "platform", "username", "device", "theme", "status", "archived_yn")
    list_filter = ("platform", "status", "archived")
    search_fields = ("username", "device__adb_id")
    autocomplete_fields = ("device", "theme")
    list_select_related = ("device", "theme")


class ContentForm(forms.ModelForm):
    extra_files = forms.CharField(
        label="Доп. файлы (URL по одному в строке)",
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "https://...\nhttps://..."}),
        required=False,
        help_text="На каждый URL создастся отдельная единица контента с теми же project/theme/created_by/тип.",
    )

    class Meta:
        model = Content
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "file_url" in self.fields and not self.instance.pk:
            self.fields["file_url"].required = False
            self.fields["file_url"].help_text = (
                "Можно оставить пустым, если первая ссылка указана в «Доп. файлы»."
            )

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk:
            return cleaned
        file_url = cleaned.get("file_url")
        extra_raw = cleaned.get("extra_files") or ""
        extras = [u.strip() for u in extra_raw.splitlines() if u.strip()]
        if not file_url and extras:
            cleaned["file_url"] = extras.pop(0)
            self.instance.file_url = cleaned["file_url"]
            cleaned["extra_files"] = "\n".join(extras)
        if not cleaned.get("file_url"):
            raise forms.ValidationError({"file_url": "Укажите ссылку на файл или хотя бы одну в «Доп. файлы»."})
        return cleaned


@admin.register(Content)
class ContentAdmin(ArchivableAdmin):
    form = ContentForm
    change_form_template = "admin/core/content/change_form.html"
    list_display = ("id", "content_type", "project", "theme", "created_by", "status", "created_at", "archived_yn")
    list_filter = ("status", "content_type", "project", "archived")
    search_fields = ("id", "name", "created_by__name", "created_by__tg", "project__name")
    autocomplete_fields = ("project", "theme")
    list_select_related = ("project", "theme", "created_by")
    fieldsets = (
        (None, {
            "fields": ("project", "theme", "content_type", "file_url", "extra_files", "status", "review_comment"),
        }),
        ("Служебное", {
            "classes": ("collapse",),
            "fields": ("name", "created_by", "archived", "created_at", "updated_at"),
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        return ("name", "created_by", "created_at", "updated_at")

    def get_form(self, request, obj=None, change=False, **kwargs):
        FormCls = super().get_form(request, obj, change=change, **kwargs)
        creator = getattr(request.user, "creator_profile", None)

        class _AutoCreatorForm(FormCls):
            def __init__(self, *args, **kw):
                super().__init__(*args, **kw)
                if not self.instance.pk and creator:
                    self.instance.created_by = creator

        return _AutoCreatorForm

    def get_changeform_initial_data(self, request):
        data = super().get_changeform_initial_data(request)
        for k in ("project", "theme", "content_type"):
            v = request.GET.get(k)
            if v:
                data[k] = v
        return data

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by_id:
            creator = getattr(request.user, "creator_profile", None)
            if not creator:
                from django.core.exceptions import ValidationError
                raise ValidationError(
                    "У вашего пользователя не привязан профиль креатора. Контент создавать нельзя."
                )
            obj.created_by = creator
        super().save_model(request, obj, form, change)
        if change:
            return
        urls = [u.strip() for u in (form.cleaned_data.get("extra_files") or "").splitlines() if u.strip()]
        for url in urls:
            Content.objects.create(
                project=obj.project,
                theme=obj.theme,
                created_by=obj.created_by,
                content_type=obj.content_type,
                file_url=url,
                status=obj.status,
            )

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        obj = form.instance
        if obj.project_id and obj.theme_id:
            ProjectTheme.objects.get_or_create(project=obj.project, theme=obj.theme)

    def response_add(self, request, obj, post_url_continue=None):
        if "_addanother_theme" in request.POST:
            url = reverse("admin:core_content_add")
            return HttpResponseRedirect(
                f"{url}?project={obj.project_id}&theme={obj.theme_id}&content_type={obj.content_type}"
            )
        if "_addanother_project" in request.POST:
            url = reverse("admin:core_content_add")
            return HttpResponseRedirect(f"{url}?project={obj.project_id}")
        return super().response_add(request, obj, post_url_continue)


@admin.register(Distribution)
class DistributionAdmin(ArchivableAdmin):
    list_display = ("id", "content", "device", "account", "status", "queue_position", "uploaded_at")
    list_filter = ("status", "archived")
    search_fields = ("content__name", "device__adb_id")
    autocomplete_fields = ("content", "device", "account")
    list_select_related = ("content", "device", "account")


@admin.register(ContentCalendar)
class ContentCalendarAdmin(ArchivableAdmin):
    list_display = ("id", "account", "planned_at", "posted_at", "status", "post_url")
    list_filter = ("status", "archived")
    search_fields = ("account__username", "post_url")
    autocomplete_fields = ("content", "account")
    list_select_related = ("content", "account")
