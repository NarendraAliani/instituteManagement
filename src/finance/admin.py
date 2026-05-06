from django.contrib import admin
from .models import FeeReceipt, ExpenseCategory, Expense

admin.site.register(FeeReceipt)
admin.site.register(ExpenseCategory)
admin.site.register(Expense)
