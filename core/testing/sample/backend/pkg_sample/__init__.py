from importlib.metadata import version

from lecture_contract import (
    Activity,
    Choice,
    ChoiceOption,
    Languages,
    LessonType,
    Manifest,
    NumberOption,
    Package,
    Setting,
    ToggleOption,
)

from pkg_sample.card import CARD

PACKAGE = Package(
    manifest=Manifest(
        id="sample",
        name="Môn mẫu",
        version=version("pkg-sample"),
        contract_version=1,
        lesson_types=[
            LessonType(
                id="basic",
                name="Tiết cơ bản",
                activities=[
                    Activity(id="start", name="Mở đầu", role="opening", share=10),
                    Activity(id="learn", name="Tìm hiểu", role="knowledge", share=50),
                    Activity(id="train", name="Luyện tập", role="practice", share=30),
                    Activity(id="use", name="Vận dụng", role="application", share=10),
                ],
            )
        ],
        options=[
            ChoiceOption(
                id="pace",
                label="Nhịp độ",
                choices=[Choice(id="slow", label="Chậm"), Choice(id="normal", label="Vừa")],
                default="normal",
            ),
            ToggleOption(id="homework", label="Có bài về nhà", default=False),
            NumberOption(id="cards", label="Số thẻ tối đa", minimum=1, maximum=10, default=4),
        ],
        core_blocks=["text", "list"],
        languages=Languages(content="vi", explanation="vi"),
        settings=[Setting(name="API_KEY", description="Khóa của dịch vụ giả")],
    ),
    blocks=[CARD],
)
