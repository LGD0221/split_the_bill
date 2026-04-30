import tempfile
import traceback
from pathlib import Path

import flet as ft

from core import (
    ALGORITHM_NAMES,
    DEFAULT_ALGORITHM_NAME,
    build_algorithm,
    calculate_split,
    canonical_algorithm_name,
)
from models import Person, format_cents, parse_money_to_cents, parse_weight
from storage import dumps_bill, loads_bill


ALGORITHM_LABELS = {
    "debt-matcher": "债务匹配",
    "max-centered": "Max Centered",
}

ACCENT = "#2563EB"
BG = "#F8FAFC"
SURFACE = "#FFFFFF"
BORDER = "#E2E8F0"
MUTED = "#64748B"
TEXT = "#0F172A"
SUCCESS = "#047857"
WARNING = "#B45309"
DANGER = "#DC2626"


class SplitTheBillFletApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.people: dict[str, Person] = {}
        self.selected_name: str | None = None
        self.current_result = None
        self.result_text_value = ""
        self.result_notice: str | None = None
        self.results_expanded = False
        self.editor_dirty = False
        self._suspend_editor_dirty = False

        self.file_picker = ft.FilePicker()
        self.page.services.append(self.file_picker)

        self.algorithm = ft.Dropdown(
            label="算法",
            value=DEFAULT_ALGORITHM_NAME,
            options=[
                ft.DropdownOption(key=name, text=ALGORITHM_LABELS[name])
                for name in ALGORITHM_NAMES
            ],
            filled=True,
            border_radius=8,
            on_select=self._mark_bill_dirty,
        )
        self.name_input = ft.TextField(
            label="姓名",
            filled=True,
            border_radius=8,
            on_change=self._mark_editor_dirty,
        )
        self.accounts_input = ft.TextField(
            label="已付金额",
            hint_text="100 50.50",
            filled=True,
            border_radius=8,
            on_change=self._mark_editor_dirty,
        )
        self.weight_input = ft.TextField(
            label="权重",
            value="1",
            filled=True,
            border_radius=8,
            on_change=self._mark_editor_dirty,
        )
        self.editor_title = ft.Text("新增参与者", size=18, weight=ft.FontWeight.BOLD, color=TEXT)
        self.editor_hint = ft.Text("填写信息后点击保存参与者。", size=12, color=MUTED)
        self.editor_feedback = ft.Text(
            "",
            size=12,
            max_lines=1,
            no_wrap=True,
            overflow=ft.TextOverflow.ELLIPSIS,
            color=WARNING,
            opacity=0,
        )
        self.editor_feedback_slot = ft.Container(
            height=18,
            alignment=ft.Alignment.CENTER_LEFT,
            content=self.editor_feedback,
        )
        self.delete_button = ft.IconButton(
            icon=ft.icons.Icons.DELETE_OUTLINED,
            icon_color=MUTED,
            tooltip="删除选中的参与者",
            disabled=True,
            on_click=self.delete_selected,
        )
        self.status_text = ft.Text("准备就绪", size=12, color=MUTED)
        self.people_count = ft.Text("0 人", size=13, color=MUTED)
        self.total_text = ft.Text("0.00 元", size=24, weight=ft.FontWeight.BOLD, color=TEXT)
        self.people_list = ft.ListView(
            spacing=8,
            padding=ft.padding.only(bottom=24),
            expand=True,
            auto_scroll=False,
            scroll=ft.ScrollMode.AUTO,
        )
        self.result_panel = ft.ListView(
            spacing=8,
            padding=0,
            expand=True,
            auto_scroll=False,
            scroll=ft.ScrollMode.AUTO,
            cache_extent=600,
            build_controls_on_demand=False,
        )
        self.result_content_host = ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            content=self.result_panel,
        )
        self.return_to_edit_text = ft.Text(
            "结果已生成。点击返回编辑继续修改参与者。",
            size=12,
            color=MUTED,
            no_wrap=False,
        )
        self.return_to_edit_banner = ft.Container(
            bgcolor="#F8FAFC",
            border=ft.border.all(1, BORDER),
            border_radius=8,
            padding=12,
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        expand=True,
                        content=self.return_to_edit_text,
                    ),
                    ft.FilledButton(
                        "返回编辑",
                        icon=ft.icons.Icons.EDIT_OUTLINED,
                        on_click=self.resume_editor,
                    ),
                ],
            ),
        )
        self.empty_people = ft.Text("暂无参与者", color=MUTED)
        self.empty_result = ft.Text("暂无结果", color=MUTED)

        self._configure_page()
        self._build()
        self._refresh()

    def _configure_page(self):
        self.page.title = "Split The Bill"
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.bgcolor = BG
        self.page.padding = 0
        self.page.window.width = 1100
        self.page.window.height = 760
        self.page.window.min_width = 390
        self.page.window.min_height = 640

    def _build(self):
        toolbar = ft.Container(
            bgcolor=SURFACE,
            border=ft.border.only(bottom=ft.BorderSide(1, BORDER)),
            padding=ft.padding.symmetric(horizontal=16, vertical=12),
            content=ft.Row(
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(
                        spacing=0,
                        expand=True,
                        controls=[
                            ft.Text("Split The Bill", size=20, weight=ft.FontWeight.BOLD, color=TEXT),
                            ft.Text("账单分摊", size=12, color=MUTED),
                        ],
                    ),
                    ft.IconButton(
                        icon=ft.icons.Icons.FOLDER_OPEN_OUTLINED,
                        tooltip="打开",
                        on_click=self.open_bill,
                    ),
                    ft.IconButton(
                        icon=ft.icons.Icons.SAVE_OUTLINED,
                        tooltip="保存",
                        on_click=self.save_bill,
                    ),
                    ft.IconButton(
                        icon=ft.icons.Icons.CONTENT_COPY_OUTLINED,
                        tooltip="复制结果",
                        on_click=self.copy_result,
                    ),
                ],
            ),
        )

        self.participants_section_host = ft.Container(
            col={"xs": 12, "md": 7},
            content=self._participants_section(),
        )
        self.editor_section_host = ft.Container(
            col={"xs": 12, "md": 5},
            content=self._editor_section(),
        )
        self.input_regions = ft.ResponsiveRow(
            spacing=16,
            run_spacing=16,
            controls=[
                self.participants_section_host,
                self.editor_section_host,
            ],
        )
        self.input_regions_shell = ft.Container(
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            animate_size=ft.Animation(280, ft.AnimationCurve.EASE_IN_OUT_CUBIC_EMPHASIZED),
            content=self.input_regions,
        )
        self.return_banner_shell = ft.Container(
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            animate_size=ft.Animation(280, ft.AnimationCurve.EASE_IN_OUT_CUBIC_EMPHASIZED),
            animate_opacity=ft.Animation(180, ft.AnimationCurve.EASE_IN_OUT),
            opacity=0,
            height=0,
            content=self.return_to_edit_banner,
        )
        self.top_section_host = ft.Container(
            animate_size=ft.Animation(260, ft.AnimationCurve.EASE_IN_OUT_CUBIC_EMPHASIZED),
            content=ft.Column(
                spacing=0,
                controls=[
                    self.input_regions_shell,
                    self.return_banner_shell,
                ],
            ),
        )
        self.result_section_host = ft.Container(
            animate_size=ft.Animation(260, ft.AnimationCurve.EASE_IN_OUT_CUBIC_EMPHASIZED),
            content=self._result_section(),
        )
        self.content_column = ft.Column(
            spacing=16,
            expand=True,
            controls=[
                self.top_section_host,
                self.result_section_host,
            ],
        )

        content = ft.Container(
            expand=True,
            padding=16,
            content=ft.GestureDetector(
                expand=True,
                mouse_cursor=ft.MouseCursor.BASIC,
                on_tap=self._dismiss_editor_from_background,
                content=self.content_column,
            ),
        )

        self.page.add(
            ft.SafeArea(
                expand=True,
                avoid_intrusions_bottom=False,
                content=ft.Column(
                    spacing=0,
                    expand=True,
                    controls=[
                        toolbar,
                        content,
                        ft.Container(
                            bgcolor=SURFACE,
                            border=ft.border.only(top=ft.BorderSide(1, BORDER)),
                            padding=ft.padding.symmetric(horizontal=8, vertical=4),
                            content=self.status_text,
                        ),
                    ],
                ),
            )
        )
        self.page.on_resize = self._handle_resize

    def _participants_section(self):
        self.people_list_container = ft.Container(
            content=self.people_list,
            border=ft.border.all(1, BORDER),
            border_radius=8,
            padding=ft.padding.only(left=8, top=8, right=8, bottom=8),
            expand=True,
        )
        return self._panel(
            ft.Column(
                spacing=14,
                controls=[
                    ft.Row(
                        controls=[
                            ft.Column(
                                spacing=2,
                                expand=True,
                                controls=[
                                    ft.Text("参与者", size=18, weight=ft.FontWeight.BOLD, color=TEXT),
                                    self.people_count,
                                ],
                            ),
                            ft.ElevatedButton(
                                "新账单",
                                icon=ft.icons.Icons.ADD,
                                on_click=self.new_bill,
                            ),
                        ]
                    ),
                    self.people_list_container,
                ],
            ),
        )

    def _editor_section(self):
        return self._panel(
            ft.Column(
                spacing=12,
                controls=[
                    ft.Row(
                        controls=[
                            ft.Column(
                                spacing=2,
                                expand=True,
                                controls=[
                                    self.editor_title,
                                    self.editor_hint,
                                    self.editor_feedback_slot,
                                ],
                            ),
                            ft.IconButton(
                                icon=ft.icons.Icons.CLEAR_OUTLINED,
                                tooltip="清空编辑区",
                                on_click=self.clear_editor,
                            ),
                            self.delete_button,
                        ],
                    ),
                    self.name_input,
                    self.accounts_input,
                    self.weight_input,
                    ft.Row(
                        alignment=ft.MainAxisAlignment.END,
                        controls=[
                            ft.OutlinedButton("清空", on_click=self.clear_editor),
                            ft.FilledButton(
                                "保存参与者",
                                icon=ft.icons.Icons.SAVE_OUTLINED,
                                on_click=self.save_person,
                            ),
                        ],
                    ),
                ],
            )
        )

    def _result_section(self):
        self.result_body_container = ft.Container(
            content=self.result_content_host,
            border=ft.border.all(1, BORDER),
            border_radius=8,
            padding=12,
            expand=True,
        )
        return self._panel(
            ft.Column(
                spacing=12,
                expand=True,
                controls=[
                    ft.Row(
                        controls=[
                            ft.Column(
                                spacing=0,
                                expand=True,
                                controls=[
                                    ft.Text("结果", size=18, weight=ft.FontWeight.BOLD, color=TEXT),
                                    ft.Text("总金额", size=12, color=MUTED),
                                ],
                            ),
                            self.total_text,
                        ],
                    ),
                    ft.Row(
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Container(
                                expand=True,
                                content=self.algorithm,
                            ),
                            ft.FilledButton(
                                "计算",
                                icon=ft.icons.Icons.CALCULATE_OUTLINED,
                                on_click=self.calculate,
                            ),
                        ],
                    ),
                    self.result_body_container,
                ],
            ),
            expand=True,
        )

    def _panel(self, content, expand=False):
        return ft.Container(
            bgcolor=SURFACE,
            border=ft.border.all(1, BORDER),
            border_radius=8,
            padding=16,
            expand=expand,
            content=content,
        )

    def _mark_bill_dirty(self, _event=None):
        self._clear_result("算法已更改，请点击“计算”。" if self.people else None)
        self._exit_results_mode()
        self._refresh()
        self._set_status("算法已更改，结果需要重新计算。")

    def _mark_editor_dirty(self, _event=None):
        if self._suspend_editor_dirty:
            return
        self._exit_results_mode()
        self.editor_dirty = self._editor_has_unsaved_changes()
        self._sync_editor_state()
        if self.editor_dirty:
            self._set_status("修改尚未保存，请先保存参与者。")
        else:
            self._set_status("编辑区无未保存修改。")

    def _clear_result(self, notice: str | None = None):
        self.current_result = None
        self.result_text_value = ""
        self.result_notice = notice

    def _set_editor_fields(self, name: str = "", accounts: str = "", weight: str = "1"):
        self._suspend_editor_dirty = True
        self.name_input.value = name
        self.accounts_input.value = accounts
        self.weight_input.value = weight
        self._suspend_editor_dirty = False
        self.editor_dirty = False

    def _input_value(self, control) -> str:
        return (control.value or "").strip()

    def _editor_has_content(self) -> bool:
        weight = self._input_value(self.weight_input)
        return bool(
            self._input_value(self.name_input)
            or self._input_value(self.accounts_input)
            or (weight and weight != "1")
        )

    def _editor_has_unsaved_changes(self) -> bool:
        if self.selected_name is None:
            return self._editor_has_content()

        person = self.people.get(self.selected_name)
        if person is None:
            return self._editor_has_content()

        accounts = " ".join(format_cents(amount) for amount in person.accounts)
        return (
            self._input_value(self.name_input) != person.name
            or self._input_value(self.accounts_input) != accounts
            or self._input_value(self.weight_input) != str(person.weight)
        )

    def _sync_editor_state(self):
        editing = self.selected_name is not None
        self.editor_dirty = self._editor_has_unsaved_changes()
        self.editor_title.value = "编辑参与者" if editing else "新增参与者"
        if editing:
            self.editor_hint.value = f"正在编辑：{self.selected_name}"
        else:
            self.editor_hint.value = "填写信息后点击保存参与者。"
        if self.editor_dirty:
            self.editor_feedback.value = "修改尚未保存，请先保存。"
            self.editor_feedback.opacity = 1
        else:
            self.editor_feedback.value = ""
            self.editor_feedback.opacity = 0
        self.delete_button.disabled = not editing
        self.delete_button.icon_color = DANGER if editing else MUTED

    def _viewport_width(self) -> float:
        return self.page.width or self.page.window.width or 1100

    def _viewport_height(self) -> float:
        return self.page.height or self.page.window.height or 760

    def _is_compact_layout(self) -> bool:
        return self._viewport_width() < 768

    def _content_area_height(self) -> float:
        height = self._viewport_height()
        # Account for toolbar, footer, outer padding, and the gap between top/result sections.
        return max(420, height - 170)

    def _compact_people_list_height(self) -> float:
        return max(200, min(280, self._content_area_height() * 0.32))

    def _compact_result_body_height(self) -> float:
        return max(220, min(320, self._content_area_height() * 0.36))

    def _input_regions_height(self) -> float:
        width = self._viewport_width()
        height = self._content_area_height()
        if width < 768:
            return max(420, min(560, height * 0.72))
        return max(390, min(470, height * 0.58))

    def _top_section_height(self) -> float:
        input_height = 0 if self.results_expanded else self._input_regions_height()
        banner_height = 76 if self.results_expanded and self.current_result is not None else 0
        return input_height + banner_height

    def _result_section_height(self) -> float:
        return max(220, self._content_area_height() - self._top_section_height() - 16)

    def _sync_layout_state(self):
        compact = self._is_compact_layout()
        self.input_regions_shell.height = 0 if self.results_expanded else (
            None if compact else self._input_regions_height()
        )
        self.input_regions_shell.opacity = 0 if self.results_expanded else 1
        self.input_regions_shell.ignore_interactions = self.results_expanded
        self.return_banner_shell.height = 76 if self.results_expanded and self.current_result is not None else 0
        self.return_banner_shell.opacity = 1 if self.results_expanded and self.current_result is not None else 0
        self.return_banner_shell.ignore_interactions = not self.results_expanded
        self.content_column.scroll = ft.ScrollMode.AUTO if compact else None
        if compact:
            self.people_list_container.expand = False
            self.people_list_container.height = self._compact_people_list_height()
            self.result_body_container.expand = False
            self.result_body_container.height = self._compact_result_body_height()
            self.top_section_host.height = None
            self.result_section_host.height = None
        else:
            self.people_list_container.expand = True
            self.people_list_container.height = None
            self.result_body_container.expand = True
            self.result_body_container.height = None
            self.top_section_host.height = self._top_section_height()
            self.result_section_host.height = self._result_section_height()
        self.participants_section_host.col = {"xs": 12, "md": 7}

    def _exit_results_mode(self):
        self.results_expanded = False

    def _enter_results_mode(self):
        if self.current_result is None:
            return
        if self._editor_has_unsaved_changes():
            return
        self.selected_name = None
        self._set_editor_fields()
        self.results_expanded = True

    def _block_for_unsaved_editor(self, action: str):
        self.editor_dirty = True
        self._sync_editor_state()
        self._show_error(action, "编辑区有未保存修改。请先保存参与者，或清空编辑区后再继续。")
        self._set_status("请先保存或清空编辑区。")

    def _handle_resize(self, _event=None):
        self._refresh()

    def _dismiss_editor_from_background(self, _event=None):
        if self.selected_name is None:
            return
        if self._editor_has_unsaved_changes():
            self._set_status("当前参与者有未保存修改，请先保存或清空后再退出编辑。")
            return
        self.selected_name = None
        self._set_editor_fields()
        self._exit_results_mode()
        self._refresh()
        self._set_status("已退出参与者编辑。")

    def resume_editor(self, _event=None):
        self._exit_results_mode()
        self.selected_name = None
        self._set_editor_fields()
        self._refresh()
        self._set_status("已返回编辑，可继续修改参与者。")

    def save_person(self, _event=None):
        name = self._input_value(self.name_input)
        if not name:
            self._show_error("输入错误", "姓名不能为空。")
            return

        try:
            accounts = [
                parse_money_to_cents(amount)
                for amount in (self.accounts_input.value or "").split()
            ]
            weight = parse_weight(self.weight_input.value)
        except ValueError as exc:
            self._show_error("输入错误", str(exc))
            return

        if self.selected_name is None and name in self.people:
            self._show_error("输入错误", f"姓名已存在：{name}")
            return
        if self.selected_name is not None and name != self.selected_name and name in self.people:
            self._show_error("输入错误", f"姓名已存在：{name}")
            return

        if self.selected_name is not None:
            self.people.pop(self.selected_name, None)

        self.people[name] = Person(name=name, accounts=accounts, weight=weight)
        self.selected_name = None
        self._exit_results_mode()
        self._set_editor_fields()
        self._clear_result("参与者已保存，可继续添加下一位，完成后点击“计算”。")
        self._refresh()
        self._set_status(f"已保存参与者：{name}。继续添加下一位，或直接计算。")

    def delete_selected(self, _event=None):
        if self.selected_name is None:
            self._show_error("删除参与者", "请先选择一个参与者。")
            return
        removed = self.selected_name
        self.people.pop(removed, None)
        self.selected_name = None
        self._exit_results_mode()
        self._set_editor_fields()
        self._clear_result("参与者已删除，请点击“计算”。" if self.people else None)
        self._refresh()
        self._set_status(f"已删除参与者：{removed}")

    def clear_editor(self, _event=None, update=True):
        self.selected_name = None
        self._exit_results_mode()
        self._set_editor_fields()
        if update:
            self._refresh()
            self._set_status("编辑区已清空")

    def new_bill(self, _event=None):
        if self.people or self.current_result is not None or self._editor_has_unsaved_changes():
            self._show_confirm(
                "新建账单",
                "这会清空当前参与者、编辑内容和结果。",
                "新建",
                self._reset_bill,
            )
            return
        self._reset_bill()

    def _reset_bill(self):
        self.people = {}
        self.selected_name = None
        self.algorithm.value = DEFAULT_ALGORITHM_NAME
        self._exit_results_mode()
        self._set_editor_fields()
        self._clear_result()
        self._refresh()
        self._set_status("已新建账单")

    async def open_bill(self, _event=None):
        if self._editor_has_unsaved_changes():
            self._block_for_unsaved_editor("打开账单")
            return

        files = await self.file_picker.pick_files(
            dialog_title="打开账单",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["json"],
            allow_multiple=False,
            with_data=True,
        )
        if not files:
            return

        picked = files[0]
        try:
            if picked.bytes:
                content = picked.bytes.decode("utf-8")
            elif picked.path:
                content = Path(picked.path).read_text(encoding="utf-8")
            else:
                raise ValueError("无法读取所选文件")
            algorithm_name, people = loads_bill(content)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            self._show_error("打开失败", str(exc))
            return

        self.people = people
        self.algorithm.value = canonical_algorithm_name(algorithm_name)
        self.selected_name = None
        self._exit_results_mode()
        self._set_editor_fields()
        self._clear_result("账单已打开，请点击“计算”。" if self.people else None)
        self._refresh()
        self._set_status(f"已打开：{picked.name}")

    async def save_bill(self, _event=None):
        if self._editor_has_unsaved_changes():
            self._block_for_unsaved_editor("保存账单")
            return

        if not self.people:
            self._show_error("保存账单", "请先添加至少一个参与者。")
            return

        content = dumps_bill(self.people, self.algorithm.value)
        payload = content.encode("utf-8")
        try:
            path = await self.file_picker.save_file(
                dialog_title="保存账单",
                file_name="split_the_bill.json",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["json"],
                src_bytes=payload,
            )
            if path:
                Path(path).write_bytes(payload)
        except (OSError, ValueError) as exc:
            self._show_error("保存失败", str(exc))
            return

        self._set_status("账单已保存")

    def calculate(self, _event=None):
        if self._editor_has_unsaved_changes():
            self._block_for_unsaved_editor("计算前先保存")
            return

        try:
            result = calculate_split(
                self.people,
                build_algorithm(self.algorithm.value),
            )
        except ValueError as exc:
            self._show_error("计算失败", str(exc))
            return

        self.current_result = result
        self.result_text_value = self._format_result_text(result)
        self.result_notice = None
        self._enter_results_mode()
        self._refresh()
        self._set_status(f"已计算：{ALGORITHM_LABELS[self.algorithm.value]}")

    async def copy_result(self, _event=None):
        if self.current_result is None:
            self.calculate()
            if self.current_result is None:
                return
        await self.page.clipboard.set(self.result_text_value)
        self._set_status("结果已复制")

    def _refresh(self):
        self._sync_editor_state()
        self._sync_layout_state()
        self._render_people()
        self._render_result()
        self.page.update()

    def _render_people(self):
        self.people_count.value = f"{len(self.people)} 人"
        self.people_list.controls.clear()

        if not self.people:
            self.people_list.controls.append(
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    height=120,
                    content=self.empty_people,
                )
            )
            return

        has_result = self.current_result is not None
        for name, person in self.people.items():
            selected = name == self.selected_name
            self.people_list.controls.append(
                ft.Container(
                    bgcolor="#EFF6FF" if selected else SURFACE,
                    border=ft.border.all(1, ACCENT if selected else BORDER),
                    border_radius=8,
                    padding=12,
                    on_click=lambda _event, person_name=name: self._select_person(person_name),
                    content=ft.Column(
                        spacing=8,
                        controls=[
                            ft.Row(
                                controls=[
                                    ft.Text(name, size=16, weight=ft.FontWeight.BOLD, color=TEXT, expand=True),
                                    ft.Text(
                                        f"权重 {person.weight} · 点击编辑",
                                        size=12,
                                        color=ACCENT if selected else MUTED,
                                    ),
                                ],
                            ),
                            ft.Row(
                                wrap=True,
                                spacing=10,
                                controls=[
                                    self._metric("已付", format_cents(person.paid_amount)),
                                    self._metric("应付", format_cents(person.payable_amount) if has_result else "-"),
                                    self._metric("结余", self._format_balance(person.balance) if has_result else "-"),
                                ],
                            ),
                        ],
                    ),
                )
            )

    def _render_result(self):
        self.result_panel.controls.clear()
        total = self.current_result.total_cents if self.current_result else sum(
            person.paid_amount for person in self.people.values()
        )
        self.total_text.value = f"{format_cents(total)} 元"

        show_empty_hint = (
            self.current_result is None
            or (self.current_result is not None and not self.results_expanded)
        )
        if show_empty_hint:
            if not self.people:
                hint = self._result_hint_line("先添加至少一名参与者")
            elif self.current_result is not None:
                hint = self._result_hint_line(
                    "结果已生成，完整转账方案已准备好。",
                    action_label="查看结果",
                    action=self._expand_result_from_hint,
                )
            elif self.result_notice:
                hint = self._result_hint_line(self.result_notice)
            else:
                hint = self._result_hint_line("已添加参与者，点击“计算”生成结果。")
            self.result_content_host.content = ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=hint,
            )
            return

        self.result_content_host.content = self.result_panel
        self.result_panel.controls.append(ft.Text("转账方案", weight=ft.FontWeight.BOLD, color=TEXT))
        if self.current_result.payments:
            for payment in self.current_result.payments:
                self.result_panel.controls.append(
                    ft.Container(
                        bgcolor="#EFF6FF",
                        border=ft.border.all(1, "#BFDBFE"),
                        border_radius=10,
                        padding=12,
                        content=ft.Text(str(payment), selectable=True, color=TEXT, size=15),
                    )
                )
        else:
            self.result_panel.controls.append(
                ft.Container(
                    bgcolor="#ECFDF5",
                    border=ft.border.all(1, "#A7F3D0"),
                    border_radius=10,
                    padding=12,
                    content=ft.Text("无需转账，当前账单已平衡。", color=SUCCESS, size=15),
                )
            )

        self.result_panel.controls.append(ft.Divider(height=16))
        self.result_panel.controls.append(ft.Text("个人明细", weight=ft.FontWeight.BOLD, color=TEXT))
        for person in self.current_result.people.values():
            self.result_panel.controls.append(
                ft.Container(
                    border=ft.border.all(1, BORDER),
                    border_radius=8,
                    padding=10,
                    content=ft.Column(
                        spacing=4,
                        controls=[
                            ft.Text(person.name, weight=ft.FontWeight.BOLD, color=TEXT),
                            ft.Text(
                                f"已付 {format_cents(person.paid_amount)} 元 · "
                                f"应付 {format_cents(person.payable_amount)} 元 · "
                                f"{self._balance_description(person.balance)}",
                                size=12,
                                color=MUTED,
                            ),
                        ],
                    ),
                )
            )

    def _expand_result_from_hint(self, _event=None):
        if self.current_result is None:
            return
        if self._editor_has_unsaved_changes():
            self._set_status("编辑区有未保存修改，请先保存或清空后再展开结果。")
            return
        self._enter_results_mode()
        self._refresh()
        self._set_status("结果已展开")

    def _select_person(self, name: str):
        if name == self.selected_name:
            if self._editor_has_unsaved_changes():
                self._set_status("当前参与者有未保存修改。")
            return
        if self._editor_has_unsaved_changes() and name != self.selected_name:
            self._block_for_unsaved_editor("切换参与者前先保存")
            return
        person = self.people[name]
        self._exit_results_mode()
        self.selected_name = name
        self._set_editor_fields(
            person.name,
            " ".join(format_cents(amount) for amount in person.accounts),
            str(person.weight),
        )
        self._refresh()
        self._set_status(f"已选择：{name}")

    def _metric(self, label: str, value: str):
        return ft.Container(
            bgcolor="#F8FAFC",
            border_radius=8,
            padding=ft.padding.symmetric(horizontal=10, vertical=6),
            content=ft.Column(
                spacing=0,
                controls=[
                    ft.Text(label, size=11, color=MUTED),
                    ft.Text(value, size=13, weight=ft.FontWeight.BOLD, color=TEXT),
                ],
            ),
        )

    def _result_hint_line(
        self,
        message: str,
        action_label: str | None = None,
        action=None,
    ):
        interactive = action_label is not None and action is not None
        icon_color = ACCENT if interactive else MUTED
        controls: list[ft.Control] = [
            ft.Icon(
                ft.icons.Icons.VISIBILITY_OUTLINED if interactive else ft.icons.Icons.INFO_OUTLINE,
                color=icon_color,
                size=18,
            ),
            ft.Container(
                expand=True,
                content=ft.Text(
                    message,
                    size=13,
                    color=MUTED,
                    no_wrap=False,
                ),
            ),
        ]
        if interactive:
            controls.append(
                ft.TextButton(
                    action_label,
                    on_click=action,
                )
            )

        return ft.Container(
            padding=ft.padding.symmetric(horizontal=2, vertical=2),
            content=ft.Row(
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=controls,
            ),
        )

    def _format_result_text(self, result) -> str:
        lines = [
            f"总金额：{format_cents(result.total_cents)} 元",
            f"算法：{ALGORITHM_LABELS[self.algorithm.value]}",
            "",
            "应付明细：",
        ]
        for person in result.people.values():
            lines.append(
                f"{person.name}：已付 {format_cents(person.paid_amount)} 元，"
                f"应付 {format_cents(person.payable_amount)} 元，"
                f"{self._balance_description(person.balance)}"
            )
        lines.extend(["", "转账方案："])
        if result.payments:
            lines.extend(str(payment) for payment in result.payments)
        else:
            lines.append("无需转账")
        return "\n".join(lines)

    def _format_balance(self, balance: int) -> str:
        if balance > 0:
            return f"-{format_cents(balance)}"
        if balance < 0:
            return f"+{format_cents(-balance)}"
        return "0.00"

    def _balance_description(self, balance: int) -> str:
        if balance > 0:
            return f"还需支付 {format_cents(balance)} 元"
        if balance < 0:
            return f"应收 {format_cents(-balance)} 元"
        return "已平账"

    def _set_status(self, message: str):
        self.status_text.value = message
        self.page.update()

    def _show_error(self, title: str, message: str):
        def close(_event=None):
            self.page.pop_dialog()
            self.page.update()

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(title),
                content=ft.Text(message),
                actions=[ft.TextButton("确定", on_click=close)],
            )
        )

    def _show_confirm(self, title: str, message: str, confirm_label: str, on_confirm):
        def close(_event=None):
            self.page.pop_dialog()
            self.page.update()

        def confirm(_event=None):
            close()
            on_confirm()

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(title),
                content=ft.Text(message),
                actions=[
                    ft.TextButton("取消", on_click=close),
                    ft.TextButton(confirm_label, on_click=confirm),
                ],
            )
        )


def main(page: ft.Page):
    try:
        SplitTheBillFletApp(page)
    except Exception as exc:
        log_path = Path(tempfile.gettempdir()) / "split_the_bill_flet_startup.log"
        log_path.write_text(traceback.format_exc(), encoding="utf-8")
        page.add(
            ft.Container(
                padding=24,
                content=ft.Column(
                    spacing=12,
                    controls=[
                        ft.Text("应用启动失败", size=22, weight=ft.FontWeight.BOLD),
                        ft.Text(str(exc), selectable=True),
                        ft.Text(f"详细日志：{log_path}", selectable=True),
                    ],
                ),
            )
        )
        page.update()


if __name__ == "__main__":
    ft.app(target=main, view=ft.AppView.FLET_APP)
