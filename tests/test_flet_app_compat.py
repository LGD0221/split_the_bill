import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FLET_APP = ROOT / "scripts" / "flet_app.py"


def dotted_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted_name(node.value)
        if base:
            return f"{base}.{node.attr}"
        return node.attr
    return None


class FletAppCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = FLET_APP.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def test_page_uses_services_list_for_file_picker(self):
        self.assertIn(".services.append(", self.source)
        self.assertNotIn(".register_service(", self.source)

    def test_buttons_do_not_use_removed_text_keyword(self):
        button_names = {"ElevatedButton", "FilledButton", "OutlinedButton", "TextButton"}
        offenders: list[tuple[str, int]] = []

        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Call):
                continue
            name = dotted_name(node.func)
            if not name or name.split(".")[-1] not in button_names:
                continue
            if any(keyword.arg == "text" for keyword in node.keywords):
                offenders.append((name, node.lineno))

        self.assertEqual(offenders, [])

    def test_alignment_uses_supported_constant(self):
        offenders = sorted(
            node.lineno
            for node in ast.walk(self.tree)
            if isinstance(node, ast.Attribute) and dotted_name(node) == "ft.alignment.center"
        )
        self.assertEqual(offenders, [])

    def test_new_bill_uses_confirmation_dialog(self):
        self.assertIn('"新账单"', self.source)
        self.assertIn("self._show_confirm(", self.source)

    def test_unsaved_editor_changes_block_sensitive_actions(self):
        guarded_actions = {
            "open_bill": "打开账单",
            "save_bill": "保存账单",
            "calculate": "计算前先保存",
        }
        for function_name, action_label in guarded_actions.items():
            function = next(
                node
                for node in self.tree.body
                if isinstance(node, ast.ClassDef) and node.name == "SplitTheBillFletApp"
                for node in node.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name
            )
            function_source = ast.get_source_segment(self.source, function)
            self.assertIn("self._editor_has_unsaved_changes()", function_source)
            self.assertIn(action_label, function_source)

    def test_result_empty_states_are_explained_in_source(self):
        self.assertIn("先添加至少一名参与者", self.source)
        self.assertIn("查看结果", self.source)
        self.assertIn("self._result_hint_line(", self.source)
        self.assertIn("self.result_content_host = ft.Container(", self.source)
        self.assertIn("self.result_content_host.content = ft.Container(", self.source)
        self.assertIn("self.result_content_host.content = self.result_panel", self.source)
        self.assertIn("no_wrap=False", self.source)
        self.assertNotIn("点击展开结果", self.source)
        self.assertIn("ft.ListView(", self.source)
        self.assertIn("padding=ft.padding.only(bottom=24)", self.source)

    def test_algorithm_selector_lives_in_result_section(self):
        class_node = next(
            node
            for node in self.tree.body
            if isinstance(node, ast.ClassDef) and node.name == "SplitTheBillFletApp"
        )
        editor_section = next(
            node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == "_editor_section"
        )
        result_section = next(
            node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == "_result_section"
        )
        editor_source = ast.get_source_segment(self.source, editor_section)
        result_source = ast.get_source_segment(self.source, result_section)

        self.assertNotIn("self.algorithm", editor_source)
        self.assertIn("self.algorithm", result_source)
        self.assertIn('"计算"', result_source)

    def test_save_person_returns_to_add_next_flow(self):
        class_node = next(
            node
            for node in self.tree.body
            if isinstance(node, ast.ClassDef) and node.name == "SplitTheBillFletApp"
        )
        save_person = next(
            node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == "save_person"
        )
        save_person_source = ast.get_source_segment(self.source, save_person)

        self.assertIn("self.selected_name = None", save_person_source)
        self.assertIn("self._set_editor_fields()", save_person_source)
        self.assertIn("继续添加下一位", save_person_source)

    def test_result_section_is_full_width_below_editor(self):
        class_node = next(
            node
            for node in self.tree.body
            if isinstance(node, ast.ClassDef) and node.name == "SplitTheBillFletApp"
        )
        build_method = next(
            node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == "_build"
        )
        build_source = ast.get_source_segment(self.source, build_method)

        self.assertIn("ft.GestureDetector(", build_source)
        self.assertIn("mouse_cursor=ft.MouseCursor.BASIC", build_source)
        self.assertIn("on_tap=self._dismiss_editor_from_background", build_source)
        self.assertIn("self.result_section_host", build_source)
        self.assertIn("self.top_section_host", build_source)
        self.assertIn("self.input_regions_shell", build_source)
        self.assertIn("self.return_banner_shell", build_source)
        self.assertNotIn("scroll=ft.ScrollMode.AUTO", build_source)
        self.assertIn("animate_size=ft.Animation(260, ft.AnimationCurve.EASE_IN_OUT_CUBIC_EMPHASIZED)", build_source)

    def test_background_click_can_exit_participant_editing(self):
        class_node = next(
            node
            for node in self.tree.body
            if isinstance(node, ast.ClassDef) and node.name == "SplitTheBillFletApp"
        )
        dismiss_method = next(
            node
            for node in class_node.body
            if isinstance(node, ast.FunctionDef) and node.name == "_dismiss_editor_from_background"
        )
        dismiss_source = ast.get_source_segment(self.source, dismiss_method)

        self.assertIn("self.selected_name is None", dismiss_source)
        self.assertIn("self._editor_has_unsaved_changes()", dismiss_source)
        self.assertIn("self._set_editor_fields()", dismiss_source)
        self.assertIn("已退出参与者编辑", dismiss_source)

    def test_calculate_enters_results_expanded_mode(self):
        class_node = next(
            node
            for node in self.tree.body
            if isinstance(node, ast.ClassDef) and node.name == "SplitTheBillFletApp"
        )
        calculate_method = next(
            node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == "calculate"
        )
        calculate_source = ast.get_source_segment(self.source, calculate_method)

        self.assertIn("self._enter_results_mode()", calculate_source)

    def test_select_person_exits_results_expanded_mode(self):
        class_node = next(
            node
            for node in self.tree.body
            if isinstance(node, ast.ClassDef) and node.name == "SplitTheBillFletApp"
        )
        select_method = next(
            node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == "_select_person"
        )
        select_source = ast.get_source_segment(self.source, select_method)

        self.assertIn("self._exit_results_mode()", select_source)

    def test_results_expanded_state_and_return_prompt_exist(self):
        self.assertIn("self.results_expanded = False", self.source)
        self.assertIn("返回编辑", self.source)
        self.assertIn("self.return_to_edit_banner", self.source)

    def test_resume_editor_exits_results_mode(self):
        class_node = next(
            node
            for node in self.tree.body
            if isinstance(node, ast.ClassDef) and node.name == "SplitTheBillFletApp"
        )
        resume_method = next(
            node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == "resume_editor"
        )
        resume_source = ast.get_source_segment(self.source, resume_method)

        self.assertIn("self._exit_results_mode()", resume_source)
        self.assertIn("已返回编辑", resume_source)

    def test_result_rendering_prioritizes_settlement_before_details(self):
        render_method = next(
            node
            for node in ast.walk(self.tree)
            if isinstance(node, ast.FunctionDef) and node.name == "_render_result"
        )
        render_source = ast.get_source_segment(self.source, render_method)

        self.assertLess(render_source.find("转账方案"), render_source.find("个人明细"))

    def test_layout_state_sets_explicit_top_and_result_heights(self):
        sync_method = next(
            node
            for node in ast.walk(self.tree)
            if isinstance(node, ast.FunctionDef) and node.name == "_sync_layout_state"
        )
        sync_source = ast.get_source_segment(self.source, sync_method)

        self.assertIn("self.input_regions_shell.height = 0 if self.results_expanded", sync_source)
        self.assertIn("self.return_banner_shell.height = 76 if self.results_expanded", sync_source)
        self.assertIn("self.top_section_host.height = self._top_section_height()", sync_source)
        self.assertIn("self.result_section_host.height = self._result_section_height()", sync_source)

    def test_editor_feedback_uses_reserved_slot_instead_of_visibility_toggle(self):
        self.assertIn("self.editor_feedback_slot", self.source)
        self.assertIn('self.editor_feedback.value = "修改尚未保存，请先保存。"', self.source)
        self.assertNotIn("self.editor_dirty_notice.visible", self.source)


if __name__ == "__main__":
    unittest.main()
