"""English/Arabic copy for the public landing page (``marketing/landing.html``).

Kept separate from ``views.py`` because it's mostly data, not logic. The
landing page is a standalone document (doesn't extend ``base.html``), so this
is a page-scoped bilingual toggle rather than Django's full i18n/gettext
machinery — the rest of the app has no locale infrastructure at all, and
wiring one page into it isn't worth the blast radius.
"""

SUPPORTED_LANGUAGES = ("en", "ar")


def resolve_language(request):
    requested = request.GET.get("lang")
    if requested in SUPPORTED_LANGUAGES:
        return requested
    cookie_lang = request.COOKIES.get("lang")
    if cookie_lang in SUPPORTED_LANGUAGES:
        return cookie_lang
    return "en"


MARKETING_STRINGS = {
    "en": {
        "dir": "ltr",
        "meta": {
            "title": "BrightBean Studio — Social Media Scheduling, Approvals & Analytics for Teams",
            "description": (
                "Plan, draft, and approve social content once, then publish it across Instagram, "
                "Facebook, LinkedIn, TikTok, YouTube and more — with a client approval portal and "
                "unified analytics, all in one calm workspace."
            ),
            "keywords": (
                "social media scheduling, content calendar, client approval workflow, social media "
                "management software, Instagram scheduler, LinkedIn scheduler, multi-platform publishing"
            ),
            "og_title": "BrightBean Studio — Social Media Scheduling, Approvals & Analytics for Teams",
            "og_description": (
                "Plan, draft, and approve social content once, then publish it across Instagram, "
                "Facebook, LinkedIn, TikTok, YouTube and more — all in one calm workspace."
            ),
            "twitter_title": "BrightBean Studio — Social Media Scheduling, Approvals & Analytics",
            "twitter_description": (
                "One calm workspace to plan, approve, and publish social content across every "
                "platform your audience uses."
            ),
            "jsonld_description": (
                "Social media scheduling platform with a visual content calendar, AI-assisted "
                "drafting, client approval workflows, a unified inbox, and cross-platform analytics."
            ),
            "jsonld_feature_list": (
                "Content calendar, AI-assisted composer, client approval portal, unified inbox, "
                "cross-platform analytics, media library"
            ),
        },
        "nav": {
            "features": "Features",
            "platforms": "Platforms",
            "pricing": "Pricing",
            "faq": "FAQ",
            "login": "Log in",
            "start_free": "Start free",
        },
        "hero": {
            "eyebrow": "Built for marketing teams & agencies",
            "title_line1": "Plan it once.",
            "title_line2": "Publish everywhere.",
            "title_line3": "Approve with confidence.",
            "subhead": (
                "BrightBean Studio brings your content calendar, AI-assisted drafting, client "
                "approvals, and cross-platform analytics into one calm workspace — so nothing "
                "ships without a sign-off, and nothing slips through the cracks."
            ),
            "cta_start": "Start free",
            "cta_pricing": "See pricing",
            "trust_1": "No setup fees",
            "trust_2": "Cancel anytime",
            "trust_3": "Client approval portal included",
            "card1_title": "This week",
            "card1_subtitle": "4 posts scheduled",
            "card1_badge": "On track",
            "card1_approved": "Approved",
            "card1_in_review": "In review",
            "card2_title": "Reach this month",
            "card2_change": "+38%",
            "card2_vs": "vs last month",
        },
        "platforms_eyebrow": "Publish everywhere your audience is",
        "features_eyebrow": "Everything in one workspace",
        "features_title": "Replace five tools with one calm workspace",
        "features_subhead": "From the first draft to the published post, every step lives in BrightBean Studio.",
        "features": [
            {"delay": "1", "icon": "calendar", "title": "Visual content calendar", "desc": "Drag, drop, and schedule weeks of posts at a glance, across every connected channel — in one unified view."},
            {"delay": "2", "icon": "sparkle", "title": "AI-assisted composer", "desc": "Draft captions, repurpose long-form content into platform-native posts, and get AI help without losing your brand voice."},
            {"delay": "3", "icon": "shield", "title": "Client approval portal", "desc": "Share a branded portal where stakeholders review and sign off on posts before they go live — no spreadsheets, no email threads."},
            {"delay": "4", "icon": "inbox", "title": "Unified inbox", "desc": "Comments and messages from every connected platform land in one inbox, so nothing slips through."},
            {"delay": "5", "icon": "chart", "title": "Cross-platform analytics", "desc": "Track reach, engagement, and performance across every platform from a single, unified dashboard."},
            {"delay": "5", "icon": "media", "title": "Media library", "desc": "Organize images, video, and brand assets once — reuse them across every post and every workspace."},
        ],
        "how_it_works_eyebrow": "How it works",
        "how_it_works_title": "From draft to published, in three steps",
        "steps": [
            {"delay": "1", "number": "1", "title": "Connect your accounts", "desc": "Link Instagram, Facebook, LinkedIn, TikTok, and more in a few clicks.", "last": False},
            {"delay": "3", "number": "2", "title": "Plan & draft", "desc": "Build your calendar, write or AI-draft captions, attach media from your library.", "last": False},
            {"delay": "5", "number": "3", "title": "Approve & publish", "desc": "Get client sign-off through the portal, then publish automatically on schedule.", "last": True},
        ],
        "pricing_eyebrow": "Pricing",
        "pricing_title": "Plans that grow with your team",
        "pricing_subhead": "Simple, transparent pricing — upgrade, downgrade, or cancel anytime from your billing settings.",
        "monthly": "Monthly",
        "yearly": "Yearly",
        "per_month": "/ month",
        "per_year": "/ year",
        "most_popular": "Most popular",
        "plan_default_desc": "Everything you need to run social across your team.",
        "workspaces_unlimited": "Unlimited workspaces",
        "members_unlimited": "Unlimited team members",
        "plan_feature_portal": "Client approval portal",
        "plan_feature_platforms": "All connected platforms & analytics",
        "get_started": "Get started",
        "log_in": "Log in",
        "pricing_empty": "Pricing is being finalized. Log in or reach out and we'll help you pick the right plan.",
        "faq_eyebrow": "FAQ",
        "faq_title": "Questions, answered",
        "faq": [
            {"q": "Which social platforms can I connect?", "a": "Facebook, Instagram, LinkedIn (personal profiles and company pages), TikTok, YouTube, Pinterest, Threads, Bluesky, Mastodon, Google Business Profile, and DEV.to — all from one connect page."},
            {"q": "Can my clients approve posts before they go live?", "a": "Yes. Every workspace can share a branded client portal where stakeholders review drafts and approve or request changes — nothing publishes until it's signed off."},
            {"q": "How do I pay, and can I cancel anytime?", "a": "We support card payments, PayPal, Thawani, and manual bank transfer. You can upgrade, downgrade, or cancel from your billing settings at any time."},
            {"q": "Is there a free plan?", "a": None},
            {"q": "Can multiple team members work in the same workspace?", "a": "Yes — invite your team with role-based access, and manage as many workspaces as your plan allows from one account."},
        ],
        "free_plan_yes": "Yes — our free plan is a great way to try BrightBean Studio with your team before you upgrade.",
        "free_plan_no": "Pricing above shows every available plan — pick the one that fits your team, and change it anytime.",
        "final_cta_title": "Ready to bring order to your content calendar?",
        "final_cta_subhead": "Connect your platforms, invite your team, and publish your first approved post today.",
        "footer_privacy": "Privacy Policy",
        "footer_terms": "Terms of Service",
        "footer_login": "Log in",
        "footer_rights": "All rights reserved.",
    },
    "ar": {
        "dir": "rtl",
        "meta": {
            "title": "BrightBean Studio — جدولة منشورات التواصل الاجتماعي والموافقات والتحليلات للفرق",
            "description": (
                "خطّط واكتب واعتمد محتوى التواصل الاجتماعي مرة واحدة، ثم انشره عبر إنستغرام وفيسبوك "
                "ولينكدإن وتيك توك ويوتيوب والمزيد — مع بوابة موافقة العملاء وتحليلات موحّدة، كل ذلك "
                "في مساحة عمل واحدة هادئة."
            ),
            "keywords": (
                "جدولة التواصل الاجتماعي، تقويم المحتوى، سير عمل موافقة العملاء، برنامج إدارة "
                "التواصل الاجتماعي، جدولة إنستغرام، جدولة لينكدإن، نشر متعدد المنصات"
            ),
            "og_title": "BrightBean Studio — جدولة منشورات التواصل الاجتماعي والموافقات والتحليلات",
            "og_description": (
                "خطّط واكتب واعتمد محتوى التواصل الاجتماعي مرة واحدة، ثم انشره عبر إنستغرام وفيسبوك "
                "ولينكدإن وتيك توك ويوتيوب والمزيد — كل ذلك في مساحة عمل واحدة هادئة."
            ),
            "twitter_title": "BrightBean Studio — جدولة ومتابعة محتوى التواصل الاجتماعي",
            "twitter_description": "مساحة عمل واحدة هادئة للتخطيط والاعتماد والنشر عبر كل منصة يستخدمها جمهورك.",
            "jsonld_description": (
                "منصة جدولة محتوى التواصل الاجتماعي مع تقويم محتوى مرئي، وكتابة بمساعدة الذكاء "
                "الاصطناعي، وسير عمل لموافقات العملاء، وصندوق وارد موحّد، وتحليلات عبر المنصات."
            ),
            "jsonld_feature_list": (
                "تقويم المحتوى، محرر بالذكاء الاصطناعي، بوابة موافقة العملاء، صندوق وارد موحّد، "
                "تحليلات عبر المنصات، مكتبة الوسائط"
            ),
        },
        "nav": {
            "features": "المزايا",
            "platforms": "المنصات",
            "pricing": "الأسعار",
            "faq": "الأسئلة الشائعة",
            "login": "تسجيل الدخول",
            "start_free": "ابدأ مجانًا",
        },
        "hero": {
            "eyebrow": "مصمم لفرق التسويق والوكالات",
            "title_line1": "خطّط مرة واحدة.",
            "title_line2": "انشر في كل مكان.",
            "title_line3": "اعتمد بثقة.",
            "subhead": (
                "يجمع BrightBean Studio تقويم المحتوى، والكتابة بمساعدة الذكاء الاصطناعي، وموافقات "
                "العملاء، وتحليلات متعددة المنصات في مساحة عمل واحدة هادئة — بحيث لا يُنشر شيء دون "
                "موافقة، ولا يفوتك شيء."
            ),
            "cta_start": "ابدأ مجانًا",
            "cta_pricing": "عرض الأسعار",
            "trust_1": "بدون رسوم إعداد",
            "trust_2": "إلغاء في أي وقت",
            "trust_3": "بوابة موافقة العملاء مُضمّنة",
            "card1_title": "هذا الأسبوع",
            "card1_subtitle": "4 منشورات مجدولة",
            "card1_badge": "على المسار الصحيح",
            "card1_approved": "معتمد",
            "card1_in_review": "قيد المراجعة",
            "card2_title": "الوصول هذا الشهر",
            "card2_change": "+38%",
            "card2_vs": "مقارنة بالشهر الماضي",
        },
        "platforms_eyebrow": "انشر أينما يتواجد جمهورك",
        "features_eyebrow": "كل شيء في مساحة عمل واحدة",
        "features_title": "استبدل خمس أدوات بمساحة عمل هادئة واحدة",
        "features_subhead": "من أول مسودة حتى النشر، كل خطوة تعيش داخل BrightBean Studio.",
        "features": [
            {"delay": "1", "icon": "calendar", "title": "تقويم محتوى مرئي", "desc": "اسحب وأفلت وجدوِل أسابيع من المنشورات بنظرة واحدة، عبر كل قناة متصلة — في عرض موحّد."},
            {"delay": "2", "icon": "sparkle", "title": "محرر مدعوم بالذكاء الاصطناعي", "desc": "اكتب التسميات التوضيحية، وحوّل المحتوى الطويل إلى منشورات مخصصة لكل منصة، دون فقدان صوت علامتك التجارية."},
            {"delay": "3", "icon": "shield", "title": "بوابة موافقة العملاء", "desc": "شارك بوابة بعلامتك التجارية حيث يراجع أصحاب المصلحة المنشورات ويوافقون عليها قبل نشرها — بلا جداول بيانات ولا رسائل بريد متناثرة."},
            {"delay": "4", "icon": "inbox", "title": "صندوق وارد موحّد", "desc": "تصل التعليقات والرسائل من كل منصة متصلة إلى صندوق وارد واحد، حتى لا يفوتك شيء."},
            {"delay": "5", "icon": "chart", "title": "تحليلات عبر المنصات", "desc": "تتبّع الوصول والتفاعل والأداء عبر كل منصة من لوحة تحكم واحدة وموحّدة."},
            {"delay": "5", "icon": "media", "title": "مكتبة الوسائط", "desc": "نظّم الصور والفيديو وأصول العلامة التجارية مرة واحدة — وأعد استخدامها في كل منشور وكل مساحة عمل."},
        ],
        "how_it_works_eyebrow": "كيف تعمل",
        "how_it_works_title": "من المسودة إلى النشر، في ثلاث خطوات",
        "steps": [
            {"delay": "1", "number": "1", "title": "اربط حساباتك", "desc": "اربط إنستغرام وفيسبوك ولينكدإن وتيك توك والمزيد بنقرات قليلة.", "last": False},
            {"delay": "3", "number": "2", "title": "خطّط واكتب المسودة", "desc": "ابنِ تقويمك، واكتب التسميات التوضيحية أو دعها للذكاء الاصطناعي، وأرفق الوسائط من مكتبتك.", "last": False},
            {"delay": "5", "number": "3", "title": "اعتمد وانشر", "desc": "احصل على موافقة العميل عبر البوابة، ثم انشر تلقائيًا حسب الجدول.", "last": True},
        ],
        "pricing_eyebrow": "الأسعار",
        "pricing_title": "خطط تنمو مع فريقك",
        "pricing_subhead": "أسعار بسيطة وشفافة — قم بالترقية أو خفض الخطة أو الإلغاء في أي وقت من إعدادات الفوترة.",
        "monthly": "شهري",
        "yearly": "سنوي",
        "per_month": "/ شهريًا",
        "per_year": "/ سنويًا",
        "most_popular": "الأكثر شيوعًا",
        "plan_default_desc": "كل ما تحتاجه لإدارة التواصل الاجتماعي عبر فريقك.",
        "workspaces_unlimited": "مساحات عمل غير محدودة",
        "members_unlimited": "أعضاء فريق غير محدودين",
        "plan_feature_portal": "بوابة موافقة العملاء",
        "plan_feature_platforms": "جميع المنصات المتصلة والتحليلات",
        "get_started": "ابدأ الآن",
        "log_in": "تسجيل الدخول",
        "pricing_empty": "الأسعار قيد الإعداد النهائي. سجّل الدخول أو تواصل معنا وسنساعدك في اختيار الخطة المناسبة.",
        "faq_eyebrow": "الأسئلة الشائعة",
        "faq_title": "أسئلة وإجابات",
        "faq": [
            {"q": "ما هي منصات التواصل الاجتماعي التي يمكنني ربطها؟", "a": "فيسبوك، إنستغرام، لينكدإن (الملفات الشخصية وصفحات الشركات)، تيك توك، يوتيوب، بينتريست، Threads، Bluesky، Mastodon، ملف أعمال جوجل، وDEV.to — كلها من صفحة ربط واحدة."},
            {"q": "هل يمكن لعملائي الموافقة على المنشورات قبل نشرها؟", "a": "نعم. يمكن لكل مساحة عمل مشاركة بوابة عملاء بعلامتها التجارية حيث يراجع أصحاب المصلحة المسودات ويوافقون عليها أو يطلبون تعديلات — لا يُنشر شيء حتى يُعتمد."},
            {"q": "كيف أدفع، وهل يمكنني الإلغاء في أي وقت؟", "a": "ندعم الدفع بالبطاقة وPayPal وثواني (Thawani) والتحويل البنكي اليدوي. يمكنك الترقية أو خفض الخطة أو الإلغاء من إعدادات الفوترة في أي وقت."},
            {"q": "هل توجد خطة مجانية؟", "a": None},
            {"q": "هل يمكن لعدة أعضاء من الفريق العمل في نفس مساحة العمل؟", "a": "نعم — ادعُ فريقك بصلاحيات حسب الدور، وأدر أكبر عدد من مساحات العمل تسمح به خطتك من حساب واحد."},
        ],
        "free_plan_yes": "نعم — خطتنا المجانية طريقة رائعة لتجربة BrightBean Studio مع فريقك قبل الترقية.",
        "free_plan_no": "الأسعار أعلاه تعرض كل الخطط المتاحة — اختر ما يناسب فريقك، وغيّرها في أي وقت.",
        "final_cta_title": "هل أنت مستعد لتنظيم تقويم المحتوى الخاص بك؟",
        "final_cta_subhead": "اربط منصاتك، وادعُ فريقك، وانشر أول منشور معتمد اليوم.",
        "footer_privacy": "سياسة الخصوصية",
        "footer_terms": "شروط الخدمة",
        "footer_login": "تسجيل الدخول",
        "footer_rights": "جميع الحقوق محفوظة.",
    },
}


def plan_capacity_labels(max_workspaces, max_members, lang):
    """Return (workspaces_label, members_label) for a plan, in ``lang``."""
    t = MARKETING_STRINGS[lang]
    if max_workspaces is None:
        workspaces_label = t["workspaces_unlimited"]
    elif lang == "ar":
        workspaces_label = f"حتى {max_workspaces} مساحة عمل"
    else:
        workspaces_label = f"Up to {max_workspaces} workspace{'s' if max_workspaces != 1 else ''}"

    if max_members is None:
        members_label = t["members_unlimited"]
    elif lang == "ar":
        members_label = f"حتى {max_members} عضو"
    else:
        members_label = f"Up to {max_members} team member{'s' if max_members != 1 else ''}"

    return workspaces_label, members_label
