"""投稿表单：同学在网页上提交自己的游戏压缩包。"""

from __future__ import annotations

from django import forms

from .models import Category, Submission


class SubmissionForm(forms.ModelForm):
    # 蜜罐字段：真人看不到，机器人会填
    website = forms.CharField(required=False, widget=forms.HiddenInput, label="")

    category = forms.ModelChoiceField(
        queryset=Category.objects.order_by("order", "id"),
        required=False,
        label="分类",
        empty_label="请选择分类",
    )

    class Meta:
        model = Submission
        fields = ("title", "category", "student_id", "student_name", "archive", "summary", "note")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "例如：霓虹贪吃蛇", "maxlength": 80}),
            "student_id": forms.TextInput(attrs={
                "placeholder": "只需要填写学号最后两位",
                "maxlength": 20,
            }),
            "student_name": forms.TextInput(attrs={"placeholder": "例如：张三", "maxlength": 30}),
            "summary": forms.TextInput(attrs={"placeholder": "一句话说清这游戏是干嘛的", "maxlength": 160}),
            "note": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "怎么玩？用了哪些库（pygame / PyQt5 / ...）？有没有已知问题？",
            }),
            "archive": forms.ClearableFileInput(attrs={"accept": ".zip,.7z,.rar"}),
        }
        labels = {
            "title": "游戏名称",
            "category": "分类",
            "student_id": "学号",
            "student_name": "姓名",
            "summary": "一句话简介",
            "note": "给老师的话",
            "archive": "游戏压缩包",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 占位符里已经说明了「只填最后两位」，不用再来一行提示
        self.fields["student_id"].help_text = ""

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("提交失败，请稍后重试。")
        return ""

    def clean_archive(self):
        archive = self.cleaned_data.get("archive")
        if archive is None:
            raise forms.ValidationError("请上传游戏压缩包")
        return archive
