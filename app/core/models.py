import re
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
TG_RE = re.compile(r"^@[a-zA-Z0-9_]{5,32}$")
NUMBER_RE = re.compile(r"^\+?\d{6,20}$")


TIMEZONE_CHOICES = [
    ("Europe/Moscow", "Москва (UTC+3)"),
    ("Europe/Kaliningrad", "Калининград (UTC+2)"),
    ("Europe/Samara", "Самара (UTC+4)"),
    ("Asia/Yekaterinburg", "Екатеринбург (UTC+5)"),
    ("Asia/Omsk", "Омск (UTC+6)"),
    ("Asia/Krasnoyarsk", "Красноярск (UTC+7)"),
    ("Asia/Irkutsk", "Иркутск (UTC+8)"),
    ("Asia/Yakutsk", "Якутск (UTC+9)"),
    ("Asia/Vladivostok", "Владивосток (UTC+10)"),
    ("Asia/Magadan", "Магадан (UTC+11)"),
    ("Asia/Kamchatka", "Камчатка (UTC+12)"),
    ("Europe/Kiev", "Киев (UTC+2/+3)"),
    ("Europe/Minsk", "Минск (UTC+3)"),
    ("Asia/Almaty", "Алматы (UTC+6)"),
    ("Asia/Tashkent", "Ташкент (UTC+5)"),
    ("Asia/Tbilisi", "Тбилиси (UTC+4)"),
    ("Asia/Yerevan", "Ереван (UTC+4)"),
    ("Asia/Baku", "Баку (UTC+4)"),
    ("Asia/Bishkek", "Бишкек (UTC+6)"),
    ("Asia/Dushanbe", "Душанбе (UTC+5)"),
    ("Europe/London", "Лондон (UTC+0/+1)"),
    ("Europe/Berlin", "Берлин (UTC+1/+2)"),
    ("Europe/Paris", "Париж (UTC+1/+2)"),
    ("Europe/Madrid", "Мадрид (UTC+1/+2)"),
    ("Europe/Rome", "Рим (UTC+1/+2)"),
    ("Europe/Warsaw", "Варшава (UTC+1/+2)"),
    ("Europe/Istanbul", "Стамбул (UTC+3)"),
    ("Asia/Dubai", "Дубай (UTC+4)"),
    ("Asia/Tel_Aviv", "Тель-Авив (UTC+2/+3)"),
    ("Asia/Bangkok", "Бангкок (UTC+7)"),
    ("Asia/Shanghai", "Шанхай (UTC+8)"),
    ("Asia/Tokyo", "Токио (UTC+9)"),
    ("Asia/Seoul", "Сеул (UTC+9)"),
    ("Australia/Sydney", "Сидней (UTC+10/+11)"),
    ("America/New_York", "Нью-Йорк (UTC-5/-4)"),
    ("America/Chicago", "Чикаго (UTC-6/-5)"),
    ("America/Denver", "Денвер (UTC-7/-6)"),
    ("America/Los_Angeles", "Лос-Анджелес (UTC-8/-7)"),
    ("America/Sao_Paulo", "Сан-Паулу (UTC-3)"),
    ("UTC", "UTC"),
]


CLOUD_STORAGE_HOSTS = (
    "drive.google.com",
    "docs.google.com",
    "dropbox.com",
    "dropboxusercontent.com",
    "onedrive.live.com",
    "1drv.ms",
    "sharepoint.com",
    "disk.yandex.ru",
    "disk.yandex.com",
    "disk.yandex.kz",
    "disk.yandex.by",
    "yadi.sk",
    "cloud.mail.ru",
    "mega.nz",
    "mega.co.nz",
    "icloud.com",
    "box.com",
    "app.box.com",
    "pcloud.com",
    "my.pcloud.com",
    "sync.com",
)


def validate_cloud_link(value):
    if not value:
        return
    try:
        host = (urlparse(value).hostname or "").lower()
    except Exception:
        raise ValidationError("Невалидный URL")
    if not host:
        raise ValidationError("Невалидный URL — не определён хост")
    if not any(host == h or host.endswith("." + h) for h in CLOUD_STORAGE_HOSTS):
        raise ValidationError(
            "Ссылка должна вести на облачное хранилище: Google Drive, Dropbox, "
            "OneDrive, Я.Диск, Облако Mail.ru, Mega, iCloud, Box, pCloud, Sync."
        )


class ActiveManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(archived=False)


class TimestampedModel(models.Model):
    archived = models.BooleanField("В архиве", default=False, db_index=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    objects = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True


class Client(TimestampedModel):
    name = models.CharField("Название", max_length=200)

    class Meta:
        ordering = ["name"]
        verbose_name = "Клиент"
        verbose_name_plural = "Клиенты"

    def __str__(self):
        return self.name


class ClientContact(models.Model):
    KIND_EMAIL = "email"
    KIND_TG = "telegram"
    KIND_NUMBER = "number"
    KIND_CHOICES = [
        (KIND_EMAIL, "Email"),
        (KIND_TG, "Telegram"),
        (KIND_NUMBER, "Телефон"),
    ]

    client = models.ForeignKey(
        Client, related_name="contacts", on_delete=models.CASCADE, verbose_name="Клиент"
    )
    kind = models.CharField("Тип", max_length=20, choices=KIND_CHOICES)
    value = models.CharField("Значение", max_length=200)
    is_primary = models.BooleanField("Основной", default=False)

    class Meta:
        verbose_name = "Контакт клиента"
        verbose_name_plural = "Контакты клиента"
        constraints = [
            models.UniqueConstraint(fields=["kind", "value"], name="uniq_contact_kind_value"),
        ]

    def clean(self):
        v = (self.value or "").strip()
        if self.kind == self.KIND_EMAIL:
            v = v.lower()
            if " " in v or not EMAIL_RE.match(v):
                raise ValidationError({"value": "Невалидный email"})
        elif self.kind == self.KIND_TG:
            if not v.startswith("@"):
                v = "@" + v
            if " " in v or not TG_RE.match(v):
                raise ValidationError({"value": "Telegram должен быть @username (5-32 a-z0-9_)"})
        elif self.kind == self.KIND_NUMBER:
            if not NUMBER_RE.match(v):
                raise ValidationError({"value": "Номер: цифры, опц. +, 6-20 знаков"})
        self.value = v

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_kind_display()}: {self.value}"


class Project(TimestampedModel):
    name = models.CharField("Название", max_length=200)
    client = models.ForeignKey(
        Client, related_name="projects", on_delete=models.PROTECT, verbose_name="Клиент"
    )
    cloud_link = models.URLField(
        "Облачная папка",
        blank=True,
        null=True,
        max_length=500,
        validators=[validate_cloud_link],
        help_text="Google Drive, Dropbox, OneDrive, Я.Диск, Облако Mail.ru и т.п.",
    )
    timezone = models.CharField(
        "Часовой пояс",
        max_length=64,
        choices=TIMEZONE_CHOICES,
        default="Europe/Moscow",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Проект"
        verbose_name_plural = "Проекты"

    def __str__(self):
        return f"{self.name} ({self.client.name})"


class Creator(TimestampedModel):
    STATUS_ACTIVE = "active"
    STATUS_PAUSED = "paused"
    STATUS_BLOCKED = "blocked"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Активен"),
        (STATUS_PAUSED, "Пауза"),
        (STATUS_BLOCKED, "Заблокирован"),
    ]

    name = models.CharField("Имя", max_length=200)
    tg = models.CharField("Telegram", max_length=64)
    email = models.EmailField("Email", blank=True, null=True)
    status = models.CharField(
        "Статус", max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE, db_index=True
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="creator_profile",
        verbose_name="Пользователь админки",
        help_text="Если креатор сам входит в админку — связать с его аккаунтом.",
    )
    projects = models.ManyToManyField(
        Project, through="CreatorProject", related_name="creators", verbose_name="Проекты"
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Креатор"
        verbose_name_plural = "Креаторы"

    def clean(self):
        v = (self.tg or "").strip()
        if v and not v.startswith("@"):
            v = "@" + v
        if not v or " " in v or not TG_RE.match(v):
            raise ValidationError({"tg": "Telegram должен быть @username (5-32 a-z0-9_)"})
        self.tg = v
        if self.email:
            self.email = self.email.strip().lower()

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.tg})"


class CreatorProject(models.Model):
    creator = models.ForeignKey(Creator, on_delete=models.CASCADE, verbose_name="Креатор")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, verbose_name="Проект")
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        verbose_name = "Креатор в проекте"
        verbose_name_plural = "Креаторы в проектах"
        constraints = [
            models.UniqueConstraint(fields=["creator", "project"], name="uniq_creator_project"),
        ]

    def __str__(self):
        return f"{self.creator.name} :: {self.project.name}"


class Theme(TimestampedModel):
    SYSTEM_USED_CONTENT = "Used Content (не участвует в распределении)"

    name = models.CharField("Название", max_length=200)
    description = models.TextField("Описание", blank=True, null=True)
    is_system = models.BooleanField("Системная", default=False)
    projects = models.ManyToManyField(
        Project, through="ProjectTheme", related_name="themes", verbose_name="Проекты"
    )
    created_by = models.ForeignKey(
        Creator,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="themes_created",
        verbose_name="Создатель",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Тема"
        verbose_name_plural = "Темы"

    def __str__(self):
        return self.name


class ProjectTheme(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, verbose_name="Проект")
    theme = models.ForeignKey(Theme, on_delete=models.CASCADE, verbose_name="Тема")
    cloud_subfolder_id = models.CharField(
        "ID подпапки в облаке", max_length=200, blank=True, null=True
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        verbose_name = "Тема в проекте"
        verbose_name_plural = "Темы в проектах"
        constraints = [
            models.UniqueConstraint(fields=["project", "theme"], name="uniq_project_theme"),
        ]

    def __str__(self):
        return f"{self.project.name} :: {self.theme.name}"


class Proxy(TimestampedModel):
    STATUS_CHOICES = [
        ("active", "Активен"),
        ("down", "Не работает"),
        ("expired", "Истёк"),
    ]
    host = models.CharField("Хост", max_length=200)
    port = models.PositiveIntegerField("Порт")
    login = models.CharField("Логин", max_length=200, blank=True, null=True)
    password = models.CharField("Пароль", max_length=200, blank=True, null=True)
    geo_country = models.CharField("Страна", max_length=100, blank=True, null=True)
    geo_city = models.CharField("Город", max_length=100, blank=True, null=True)
    timezone = models.CharField(
        "Часовой пояс",
        max_length=64,
        choices=TIMEZONE_CHOICES,
        blank=True,
        null=True,
    )
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default="active")
    checked_at = models.DateTimeField("Последняя проверка", blank=True, null=True)

    class Meta:
        verbose_name = "Прокси"
        verbose_name_plural = "Прокси"
        constraints = [
            models.UniqueConstraint(fields=["host", "port"], name="uniq_proxy_host_port"),
        ]

    def __str__(self):
        return f"{self.host}:{self.port} [{self.geo_country or '-'}]"


class Device(TimestampedModel):
    STATUS_CHOICES = [
        ("online", "В сети"),
        ("offline", "Не в сети"),
        ("maintenance", "Обслуживание"),
    ]
    adb_id = models.CharField("ADB ID", max_length=64, unique=True, db_index=True)
    model = models.CharField("Модель", max_length=100, blank=True, null=True)
    mac = models.CharField("MAC", max_length=32, blank=True, null=True)
    ip = models.GenericIPAddressField("IP", blank=True, null=True, protocol="IPv4")
    display_name = models.CharField("Отображаемое имя", max_length=200, blank=True, null=True)
    project = models.ForeignKey(
        Project,
        related_name="devices",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Проект",
    )
    proxy = models.ForeignKey(
        Proxy,
        related_name="devices",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Прокси",
    )
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default="offline")

    class Meta:
        ordering = ["adb_id"]
        verbose_name = "Устройство"
        verbose_name_plural = "Устройства"

    def __str__(self):
        return self.display_name or f"{self.model or 'device'}/{self.adb_id[-4:]}"


class Account(TimestampedModel):
    PLATFORM_CHOICES = [
        ("tiktok", "TikTok"),
        ("instagram", "Instagram"),
        ("youtube", "YouTube"),
    ]
    STATUS_CHOICES = [
        ("warmup", "Прогрев"),
        ("lead_gen", "Лидогенерация"),
        ("active", "Активный"),
        ("banned", "Забанен"),
        ("risk", "Риск"),
    ]
    device = models.ForeignKey(
        Device, related_name="accounts", on_delete=models.PROTECT, verbose_name="Устройство"
    )
    theme = models.ForeignKey(
        Theme,
        related_name="accounts",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Тема",
    )
    platform = models.CharField("Платформа", max_length=20, choices=PLATFORM_CHOICES)
    username = models.CharField("Юзернейм", max_length=200)
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default="warmup")

    class Meta:
        verbose_name = "Аккаунт"
        verbose_name_plural = "Аккаунты"
        constraints = [
            models.UniqueConstraint(fields=["platform", "username"], name="uniq_account_platform_username"),
        ]

    def __str__(self):
        return f"{self.get_platform_display()}:@{self.username}"


class Content(TimestampedModel):
    STATUS_NEW = "new"
    STATUS_NEEDS_REVISION = "needs_revision"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_IN_PLAN = "in_plan"
    STATUS_CHOICES = [
        (STATUS_NEW, "Новый"),
        (STATUS_NEEDS_REVISION, "На доработку"),
        (STATUS_APPROVED, "Согласован"),
        (STATUS_REJECTED, "Отклонён"),
        (STATUS_IN_PLAN, "В контент-плане"),
    ]
    TYPE_VIDEO = "video"
    TYPE_IMAGE = "image"
    TYPE_CAROUSEL = "carousel"
    TYPE_CHOICES = [
        (TYPE_VIDEO, "Видео"),
        (TYPE_IMAGE, "Изображение"),
        (TYPE_CAROUSEL, "Карусель"),
    ]

    project = models.ForeignKey(
        Project, related_name="contents", on_delete=models.PROTECT, verbose_name="Проект"
    )
    theme = models.ForeignKey(
        Theme,
        related_name="contents",
        on_delete=models.PROTECT,
        verbose_name="Тема",
    )
    created_by = models.ForeignKey(
        Creator,
        on_delete=models.PROTECT,
        related_name="created_contents",
        verbose_name="Креатор",
    )
    content_type = models.CharField(
        "Тип контента", max_length=20, choices=TYPE_CHOICES, default=TYPE_VIDEO, db_index=True
    )
    file_url = models.URLField(
        "Ссылка на файл",
        max_length=500,
        validators=[validate_cloud_link],
        help_text="Google Drive, Dropbox, OneDrive, Я.Диск, Облако Mail.ru и т.п.",
    )
    name = models.CharField("Название", max_length=300, blank=True)
    status = models.CharField(
        "Статус", max_length=20, choices=STATUS_CHOICES, default=STATUS_NEW, db_index=True
    )
    review_comment = models.TextField("Комментарий проверяющего", blank=True, null=True)

    class Meta:
        verbose_name = "Контент"
        verbose_name_plural = "Контент"

    def clean(self):
        if self.created_by_id and self.project_id:
            if not CreatorProject.objects.filter(
                creator_id=self.created_by_id, project_id=self.project_id
            ).exists():
                raise ValidationError(
                    {"created_by": "Креатор не привязан к этому проекту. Сначала добавьте его в проект."}
                )

    def __str__(self):
        return self.name or f"content_{self.pk}"


class Distribution(TimestampedModel):
    STATUS_CHOICES = [
        ("planned", "Запланировано"),
        ("uploaded", "Залито"),
        ("posted", "Опубликовано"),
        ("failed", "Ошибка"),
    ]
    content = models.ForeignKey(
        Content, related_name="distributions", on_delete=models.CASCADE, verbose_name="Контент"
    )
    device = models.ForeignKey(
        Device, related_name="distributions", on_delete=models.PROTECT, verbose_name="Устройство"
    )
    account = models.ForeignKey(
        Account,
        related_name="distributions",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Аккаунт",
    )
    queue_position = models.PositiveIntegerField("Позиция в очереди", default=0)
    status = models.CharField(
        "Статус", max_length=20, choices=STATUS_CHOICES, default="planned", db_index=True
    )
    distributed_at = models.DateTimeField("Распределено", blank=True, null=True)
    uploaded_at = models.DateTimeField("Залито", blank=True, null=True)
    verified_at = models.DateTimeField("Проверено", blank=True, null=True)

    class Meta:
        verbose_name = "Распределение"
        verbose_name_plural = "Распределения"

    def __str__(self):
        return f"{self.content.name} → {self.device}"


class ContentCalendar(TimestampedModel):
    STATUS_CHOICES = [
        ("planned", "Запланировано"),
        ("posted", "Опубликовано"),
        ("failed", "Ошибка"),
    ]
    content = models.ForeignKey(
        Content,
        related_name="calendar_items",
        on_delete=models.CASCADE,
        verbose_name="Контент",
    )
    account = models.ForeignKey(
        Account,
        related_name="calendar_items",
        on_delete=models.PROTECT,
        verbose_name="Аккаунт",
    )
    planned_at = models.DateTimeField("Запланировано на")
    posted_at = models.DateTimeField("Опубликовано", blank=True, null=True)
    post_url = models.URLField("Ссылка на пост", max_length=500, blank=True, null=True)
    platform_post_id = models.CharField("ID поста на платформе", max_length=200, blank=True, null=True)
    status = models.CharField(
        "Статус", max_length=20, choices=STATUS_CHOICES, default="planned", db_index=True
    )

    class Meta:
        ordering = ["planned_at"]
        verbose_name = "Календарь публикаций"
        verbose_name_plural = "Календарь публикаций"

    def __str__(self):
        return f"{self.account} @ {self.planned_at:%Y-%m-%d %H:%M}"
