"""
پیکربندی نگاشت ستون‌ها (Mapping) برای Import فایل اکسل.

هدف: به هر شرکت جدید (نه فقط زرکام) اجازه بدهیم فایل اکسل خودش را - با نام شیت‌ها و
ستون‌های متفاوت - وارد سیستم کند. کاربر (یا ادمین در مرحله onboarding) یک JSON نگاشت
می‌سازد که مشخص می‌کند کدام ستون اکسل به کدام فیلد منطقی سیستم متصل می‌شود.
این فایل، نگاشت پیش‌فرض بر اساس ساختار واقعی فایل زرکام (v16) است و می‌تواند
برای هر Organization به صورت جداگانه override و در دیتابیس ذخیره شود.
"""

DEFAULT_MAPPING = {
    "materials_sheet": {
        "sheet_name": "مستر_دیتا_مواد",
        "header_row": 2,
        "columns": {
            "row_number": "ردیف",
            "code": "کد کالا",
            "name": "شرح کالا",
            "unit": "واحد",
            "lead_time_days": "لیدتایم تدارک (روز)",
            "order_quantity_multiple": "Lot Multiple",
            "unit_cost": "قیمت واحد (تومان)",
        },
    },
    "materials_enrichment_sheet": {
        # شیت غنی‌تر با پارامترهای آماری - برای تکمیل Safety Stock واقعی (نه صفر)
        "sheet_name": "کالاها_مواد",
        "header_row": 2,
        "columns": {
            "code": "کد کالا",
            "service_level_z": "Z-Score (کلاس‌محور)",
            "demand_std_dev": "انحراف معیار مصرف روزانه",
            "safety_stock_override": "موجودی ایمنی دستی (Override)",
            "safety_stock_calculated": "موجودی ایمنی (SS)",
            "eoq": "EOQ",
            "annual_usage_value": "ارزش مصرف سالانه (تومان)",
            "holding_cost": "هزینه نگهداری واحد سالانه (تومان)",
        },
    },
    "bom_sheet": {
        "sheet_name": "BOM_ریز",
        "header_row": 1,
        "columns": {
            "parent_product_code": "کد محصول",
            "parent_product_name": "شرح محصول",
            "material_code": "کد ماده/ملزوم",
            "material_name": "شرح ماده/ملزوم",
            "quantity_per": "نرخ مصرف (به ازای ۱کیلوگرم)",
            "unit": "واحد",
        },
    },
    "mps_sheet": {
        "sheet_name": "MPS_ماهانه",
        "header_row": 2,
        "product_code_col": "کد محصول",
        "product_name_col": "نام محصول",
        "first_month_col_index": 5,  # ستون E (1-based) - اولین ماه از ۳۶ ماه افق
        "month_count": 36,
    },
    "inventory_sheet": {
        "sheet_name": "ورود_موجودی",
        "header_row": 2,
        "columns": {
            "row_number": "ردیف",
            "code": "کد کالا",  # این ستون ممکن است خالی باشد - در این صورت با تناظر ردیف با مستر_دیتا_مواد پر می‌شود
            # ستون «موجودی خالص در دسترس (محاسبه‌شده)» فرمولی است و در فایل ذخیره‌شده cache نشده (خالی است)؛
            # به‌جای آن، موجودی خالص را خودمان از فیزیکی منهای مسدود/بازرسی کیفیت می‌سازیم.
            "total_physical": "موجودی کل فیزیکی",
            "blocked": "موجودی مسدود (Blocked)",
            "quality_inspection": "موجودی در بازرسی کیفیت (QI)",
        },
        # رفع باگ کشف‌شده در import قبلی: اگر ستون کد کالا خالی بود، از تناظر شماره ردیف با
        # شیت مستر_دیتا_مواد استفاده می‌کنیم (fallback_join_on_row_number)
        "fallback_join_on_row_number": True,
    },
    "incoming_orders_sheet": {
        "sheet_name": "سفارشات_راه",
        "header_row": 2,
        "columns": {
            "code": "کد کالا",
            "quantity": "مقدار سفارش باز",
            "due_month_index": "ماه برآوردی رسید (۱ تا ۳۶)",
            "order_type": "نوع سند (PO/PR)",
        },
    },
    "parameters_sheet": {
        "sheet_name": "پارامترها",
        "name_col": 1,
        "value_col": 2,
        "general_params_rows": (5, 19),
        "service_level_class_row": 40,   # ستون‌های ۲ تا ۱۰ = AX..CZ
        "service_level_value_row": 41,
        "class_start_col": 2,
        "abc_a_threshold_row": 34,
        "abc_b_threshold_row": 35,
        "xyz_x_threshold_row": 36,
        "xyz_y_threshold_row": 37,
        "month_name_row": 30,
        "month_start_col": 2,
        "month_count": 36,
    },
    "demand_signal_sheet": {
        # میانگین نرخ فروش ۷ روز اخیر - سیگنال تقاضای واقعی مستقل از MPS
        "sheet_name": "میانگین 7 روز",
        "header_row": 1,
        "columns": {"product_code": "کد محصول", "avg_daily_rate": "میانگین نرخ فروش 7 روز اخیر(تن)"},
    },
    "finished_goods_sheet": {
        # موجودی کالای ساخته‌شده در انبار فروش - بدون هدر مشخص در فایل اصلی
        "sheet_name": "موجودی",
        "header_row": None,  # بدون ردیف هدر - داده از ردیف ۲ شروع می‌شود
        "data_start_row": 2,
        "product_code_col": 0,
        "on_hand_col": 2,
        "secondary_col": 3,
    },
    "mps_semi_finished_sheet": {
        "sheet_name": "MPS_نیمه‌ساخته",
        "header_row": 2,
        "product_code_col": "کد نیمه\u200cساخته",
        "product_name_col": "نام نیمه\u200cساخته",
        "first_month_col_index": 5,
        "month_count": 36,
    },
    "production_line_map_sheet": {
        # نگاشت محصول -> خط تولید - معادل شیت «نقشه_برنامه_روزانه»
        "sheet_name": "نقشه_برنامه_روزانه",
        "header_row": 2,
        "columns": {"product_code": "کد محصول", "production_line": "خط تولید"},
    },
}
