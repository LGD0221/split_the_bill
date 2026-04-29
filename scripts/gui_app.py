import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import (
    ALGORITHM_NAMES,
    DEFAULT_ALGORITHM_NAME,
    build_algorithm,
    calculate_split,
    canonical_algorithm_name,
)
from models import Person, format_cents, parse_money_to_cents, parse_weight
from storage import load_bill, save_bill


ALGORITHM_LABELS = {
    "debt-matcher": "债务匹配（默认）",
    "max-centered": "Max Centered（旧算法）",
}


class SplitTheBillApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Split The Bill")
        self.geometry("1040x680")
        self.minsize(900, 580)

        self.people: dict[str, Person] = {}
        self.selected_name: str | None = None
        self.current_result = None

        self.algorithm_var = tk.StringVar(value=DEFAULT_ALGORITHM_NAME)
        self.name_var = tk.StringVar()
        self.accounts_var = tk.StringVar()
        self.weight_var = tk.StringVar(value="1")
        self.status_var = tk.StringVar(value="准备就绪")

        self._build_menu()
        self._build_layout()
        self._bind_shortcuts()
        self._refresh_table()
        self._set_result_text("添加参与者后点击“计算”查看分账结果。")

    def _build_menu(self):
        menu_bar = tk.Menu(self)
        file_menu = tk.Menu(menu_bar, tearoff=False)
        file_menu.add_command(label="新建", command=self.new_bill, accelerator="Ctrl+N")
        file_menu.add_command(label="打开 JSON", command=self.open_bill, accelerator="Ctrl+O")
        file_menu.add_command(label="保存 JSON", command=self.save_bill, accelerator="Ctrl+S")
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.destroy)
        menu_bar.add_cascade(label="文件", menu=file_menu)
        self.config(menu=menu_bar)

    def _build_layout(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(self, padding=(12, 10, 12, 4))
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(3, weight=1)

        ttk.Label(toolbar, text="算法").grid(row=0, column=0, sticky="w")
        self.algorithm_combo = ttk.Combobox(
            toolbar,
            textvariable=self.algorithm_var,
            values=ALGORITHM_NAMES,
            state="readonly",
            width=18,
        )
        self.algorithm_combo.grid(row=0, column=1, padx=(8, 12), sticky="w")
        ttk.Button(toolbar, text="计算", command=self.calculate).grid(row=0, column=2, padx=(0, 8))
        ttk.Button(toolbar, text="复制结果", command=self.copy_result).grid(row=0, column=3, sticky="w")
        ttk.Button(toolbar, text="打开", command=self.open_bill).grid(row=0, column=4, padx=(8, 4))
        ttk.Button(toolbar, text="保存", command=self.save_bill).grid(row=0, column=5, padx=(4, 0))

        paned = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        paned.grid(row=1, column=0, sticky="nsew", padx=12, pady=8)

        left = ttk.Frame(paned, padding=(0, 0, 8, 0))
        right = ttk.Frame(paned, padding=(8, 0, 0, 0))
        paned.add(left, weight=3)
        paned.add(right, weight=2)

        self._build_people_table(left)
        self._build_editor(right)
        self._build_result(right)

        status = ttk.Label(self, textvariable=self.status_var, anchor="w", padding=(12, 4))
        status.grid(row=2, column=0, sticky="ew")

    def _build_people_table(self, parent):
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)

        table_frame = ttk.LabelFrame(parent, text="参与者")
        table_frame.grid(row=0, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        columns = ("name", "paid", "weight", "payable", "balance")
        self.people_table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        headings = {
            "name": "姓名",
            "paid": "已付",
            "weight": "权重",
            "payable": "应付",
            "balance": "结余",
        }
        widths = {
            "name": 150,
            "paid": 90,
            "weight": 70,
            "payable": 90,
            "balance": 90,
        }
        for column in columns:
            self.people_table.heading(column, text=headings[column])
            self.people_table.column(column, width=widths[column], anchor="center")

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.people_table.yview)
        self.people_table.configure(yscrollcommand=scrollbar.set)
        self.people_table.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.people_table.bind("<<TreeviewSelect>>", self._on_table_select)

        buttons = ttk.Frame(parent, padding=(0, 8, 0, 0))
        buttons.grid(row=1, column=0, sticky="ew")
        ttk.Button(buttons, text="清空账单", command=self.new_bill).pack(side=tk.LEFT)
        ttk.Button(buttons, text="删除选中", command=self.delete_selected).pack(side=tk.LEFT, padx=8)
        ttk.Button(buttons, text="清空编辑", command=self.clear_editor).pack(side=tk.LEFT)

    def _build_editor(self, parent):
        parent.columnconfigure(0, weight=1)
        editor = ttk.LabelFrame(parent, text="编辑参与者")
        editor.grid(row=0, column=0, sticky="ew")
        editor.columnconfigure(1, weight=1)

        ttk.Label(editor, text="姓名").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 6))
        ttk.Entry(editor, textvariable=self.name_var).grid(row=0, column=1, sticky="ew", padx=10, pady=(10, 6))

        ttk.Label(editor, text="已付金额").grid(row=1, column=0, sticky="w", padx=10, pady=6)
        ttk.Entry(editor, textvariable=self.accounts_var).grid(row=1, column=1, sticky="ew", padx=10, pady=6)

        ttk.Label(editor, text="权重").grid(row=2, column=0, sticky="w", padx=10, pady=6)
        ttk.Entry(editor, textvariable=self.weight_var).grid(row=2, column=1, sticky="ew", padx=10, pady=6)

        helper = ttk.Label(editor, text="金额可输入多笔，用空格分隔，例如：100 50.5")
        helper.grid(row=3, column=0, columnspan=2, sticky="w", padx=10, pady=(0, 8))

        actions = ttk.Frame(editor)
        actions.grid(row=4, column=0, columnspan=2, sticky="e", padx=10, pady=(0, 10))
        ttk.Button(actions, text="保存参与者", command=self.save_person).pack(side=tk.RIGHT)
        ttk.Button(actions, text="清空", command=self.clear_editor).pack(side=tk.RIGHT, padx=8)

    def _build_result(self, parent):
        parent.rowconfigure(1, weight=1)
        result_frame = ttk.LabelFrame(parent, text="结果")
        result_frame.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        result_frame.rowconfigure(0, weight=1)
        result_frame.columnconfigure(0, weight=1)

        self.result_text = tk.Text(result_frame, wrap="word", height=16, state="disabled")
        scrollbar = ttk.Scrollbar(result_frame, orient=tk.VERTICAL, command=self.result_text.yview)
        self.result_text.configure(yscrollcommand=scrollbar.set)
        self.result_text.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

    def _bind_shortcuts(self):
        self.bind("<Control-n>", lambda _event: self.new_bill())
        self.bind("<Control-o>", lambda _event: self.open_bill())
        self.bind("<Control-s>", lambda _event: self.save_bill())
        self.bind("<F5>", lambda _event: self.calculate())

    def _build_person_from_editor(self) -> Person | None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("输入错误", "姓名不能为空。")
            return None

        try:
            accounts = [
                parse_money_to_cents(amount)
                for amount in self.accounts_var.get().split()
            ]
            weight = parse_weight(self.weight_var.get())
        except ValueError as exc:
            messagebox.showerror("输入错误", str(exc))
            return None

        return Person(name=name, accounts=accounts, weight=weight)

    def save_person(self):
        person = self._build_person_from_editor()
        if person is None:
            return

        selected = self.selected_name
        if selected is None and person.name in self.people:
            messagebox.showerror("输入错误", f"姓名已存在：{person.name}")
            return
        if selected is not None and person.name != selected and person.name in self.people:
            messagebox.showerror("输入错误", f"姓名已存在：{person.name}")
            return

        if selected is not None:
            self.people.pop(selected, None)
        self.people[person.name] = person
        self.selected_name = person.name
        self.current_result = None
        self._set_result_text("账单已更新，点击“计算”刷新结果。")
        self._refresh_table(preserve_selection=person.name)
        self._set_status(f"已保存参与者：{person.name}")

    def delete_selected(self):
        selected = self._selected_table_name()
        if selected is None:
            messagebox.showinfo("删除参与者", "请先选择一个参与者。")
            return
        self.people.pop(selected, None)
        self.selected_name = None
        self.current_result = None
        self.clear_editor()
        self._set_result_text("账单已更新，点击“计算”刷新结果。")
        self._refresh_table()
        self._set_status(f"已删除参与者：{selected}")

    def clear_editor(self):
        self.selected_name = None
        self.people_table.selection_remove(*self.people_table.selection())
        self.name_var.set("")
        self.accounts_var.set("")
        self.weight_var.set("1")

    def new_bill(self):
        if self.people and not messagebox.askyesno("新建账单", "清空当前账单？"):
            return
        self.people = {}
        self.selected_name = None
        self.current_result = None
        self.algorithm_var.set(DEFAULT_ALGORITHM_NAME)
        self.clear_editor()
        self._refresh_table()
        self._set_result_text("添加参与者后点击“计算”查看分账结果。")
        self._set_status("已新建账单")

    def open_bill(self):
        path = filedialog.askopenfilename(
            title="打开账单",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")],
        )
        if not path:
            return
        try:
            algorithm_name, people = load_bill(path)
        except ValueError as exc:
            messagebox.showerror("打开失败", str(exc))
            return

        self.people = people
        self.selected_name = None
        self.current_result = None
        self.algorithm_var.set(canonical_algorithm_name(algorithm_name))
        self.clear_editor()
        self._refresh_table()
        self._set_result_text("账单已载入，点击“计算”查看分账结果。")
        self._set_status(f"已打开：{path}")

    def save_bill(self):
        if not self.people:
            messagebox.showinfo("保存账单", "请先添加至少一个参与者。")
            return
        path = filedialog.asksaveasfilename(
            title="保存账单",
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")],
        )
        if not path:
            return
        try:
            save_bill(path, self.people, self.algorithm_var.get())
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc))
            return
        self._set_status(f"已保存：{path}")

    def calculate(self):
        try:
            algorithm = build_algorithm(self.algorithm_var.get())
            result = calculate_split(self.people, algorithm)
        except ValueError as exc:
            messagebox.showerror("计算失败", str(exc))
            return

        self.current_result = result
        self._refresh_table(preserve_selection=self.selected_name)
        self._set_result_text(self._format_result(result))
        label = ALGORITHM_LABELS.get(self.algorithm_var.get(), self.algorithm_var.get())
        self._set_status(f"已计算：{label}")

    def copy_result(self):
        if self.current_result is None:
            self.calculate()
            if self.current_result is None:
                return
        content = self.result_text.get("1.0", "end").strip()
        if not content:
            return
        self.clipboard_clear()
        self.clipboard_append(content)
        self._set_status("结果已复制到剪贴板")

    def _refresh_table(self, preserve_selection: str | None = None):
        self.people_table.delete(*self.people_table.get_children())
        has_result = self.current_result is not None

        for name, person in self.people.items():
            payable = format_cents(person.payable_amount) if has_result else "-"
            balance = self._format_balance(person.balance) if has_result else "-"
            self.people_table.insert(
                "",
                "end",
                iid=name,
                values=(
                    name,
                    format_cents(person.paid_amount),
                    str(person.weight),
                    payable,
                    balance,
                ),
            )

        selected = preserve_selection if preserve_selection in self.people else None
        if selected:
            self.people_table.selection_set(selected)
            self.people_table.focus(selected)

    def _on_table_select(self, _event):
        selected = self._selected_table_name()
        if selected is None:
            return
        person = self.people[selected]
        self.selected_name = selected
        self.name_var.set(person.name)
        self.accounts_var.set(" ".join(format_cents(amount) for amount in person.accounts))
        self.weight_var.set(str(person.weight))

    def _selected_table_name(self) -> str | None:
        selected = self.people_table.selection()
        if not selected:
            return None
        return selected[0]

    def _set_result_text(self, text: str):
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", "end")
        self.result_text.insert("1.0", text)
        self.result_text.configure(state="disabled")

    def _format_result(self, result) -> str:
        lines = [
            f"总金额：{format_cents(result.total_cents)} 元",
            f"算法：{ALGORITHM_LABELS.get(self.algorithm_var.get(), self.algorithm_var.get())}",
            "",
            "应付明细：",
        ]

        for name, person in result.people.items():
            lines.append(
                f"{name}：已付 {format_cents(person.paid_amount)} 元，"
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
        self.status_var.set(message)


def main():
    app = SplitTheBillApp()
    app.mainloop()


if __name__ == "__main__":
    main()
