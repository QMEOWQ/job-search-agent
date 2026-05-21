from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(frozen=True)
class PlatformSpec:
    key: str
    name: str
    quota: int
    site_filters: tuple[str, ...]


PLATFORM_CATALOG: dict[str, tuple[str, tuple[str, ...]]] = {
    "boss": ("BOSS直聘", ("site:zhipin.com",)),
    "zhipin": ("BOSS直聘", ("site:zhipin.com",)),
    "zhilian": ("智联招聘", ("site:zhaopin.com", "site:sou.zhaopin.com")),
    "zhaopin": ("智联招聘", ("site:zhaopin.com", "site:sou.zhaopin.com")),
    "51job": ("前程无忧", ("site:51job.com", "site:jobs.51job.com")),
    "qiancheng": ("前程无忧", ("site:51job.com", "site:jobs.51job.com")),
    "liepin": ("猎聘", ("site:liepin.com",)),
    "lagou": ("拉勾", ("site:lagou.com",)),
    "shixiseng": ("实习僧", ("site:shixiseng.com",)),
    "yingjiesheng": ("应届生求职网", ("site:yingjiesheng.com",)),
    "nowcoder": ("牛客招聘", ("site:nowcoder.com/jobs",)),
    "maimai": ("脉脉高聘", ("site:maimai.cn",)),
    "bytedance": ("字节跳动招聘", ("site:jobs.bytedance.com",)),
    "alibaba": ("阿里巴巴校招", ("site:campus.alibaba.com",)),
    "tencent": ("腾讯校招", ("site:campus.tencent.com",)),
    "meituan": ("美团招聘", ("site:zhaopin.meituan.com",)),
    "jd": ("京东校招", ("site:campus.jd.com",)),
    "baidu": ("百度校招", ("site:talent.baidu.com",)),
    "huawei": ("华为招聘", ("site:career.huawei.com",)),
}


REGULAR_RANDOM_PLATFORM_KEYS = (
    "boss",
    "zhilian",
    "51job",
    "liepin",
    "lagou",
    "shixiseng",
    "yingjiesheng",
    "nowcoder",
    "maimai",
)


def is_numeric_multi(raw_value: str | None) -> bool:
    return raw_value is not None and raw_value.strip().isdigit()


def parse_multi_count(raw_value: str | None) -> int | None:
    if not is_numeric_multi(raw_value):
        return None
    count = int(str(raw_value).strip())
    if count <= 0:
        raise ValueError("--multi must be a positive integer.")
    return count


def parse_multi_platforms(raw_value: str | None) -> list[PlatformSpec]:
    if raw_value is None or raw_value.strip() == "":
        return []
    if is_numeric_multi(raw_value):
        return []

    platform_specs: list[PlatformSpec] = []
    for raw_item in raw_value.split(","):
        item = raw_item.strip()
        if not item:
            continue

        if "=" not in item:
            raise ValueError(f"Invalid --multi item: {item}. Expected platform=count.")

        raw_key, raw_quota = item.split("=", maxsplit=1)
        platform_key = raw_key.strip().lower()
        if platform_key not in PLATFORM_CATALOG:
            supported_platforms = ", ".join(sorted(PLATFORM_CATALOG))
            raise ValueError(
                f"Unsupported platform: {platform_key}. "
                f"Supported platforms: {supported_platforms}."
            )

        quota = int(raw_quota.strip())
        if quota <= 0:
            raise ValueError(f"Platform quota must be positive: {item}.")

        platform_name, site_filters = PLATFORM_CATALOG[platform_key]
        platform_specs.append(
            PlatformSpec(
                key=platform_key,
                name=platform_name,
                quota=quota,
                site_filters=site_filters,
            )
        )

    return platform_specs


def random_platform_specs(count: int, quota: int) -> list[PlatformSpec]:
    regular_platforms = {
        platform_key: PLATFORM_CATALOG[platform_key]
        for platform_key in REGULAR_RANDOM_PLATFORM_KEYS
    }
    if count > len(regular_platforms):
        raise ValueError(
            f"--multi count cannot exceed {len(regular_platforms)} regular platforms."
        )

    selected_keys = random.SystemRandom().sample(list(regular_platforms), count)
    return [
        PlatformSpec(
            key=platform_key,
            name=platform_name,
            quota=quota,
            site_filters=site_filters,
        )
        for platform_key, (platform_name, site_filters) in regular_platforms.items()
        if platform_key in selected_keys
    ]

