TEMPLATES = [
    {
        "name": "Quick Meeting Ask",
        "subject": "Quick call about {{app_name}}?",
        "body": """Hi {{developer_name}},

I came across {{app_name}} and really like what you've built.

I'd love to jump on a quick 15-minute call to explore if there's a way we could work together — whether that's a partnership, collaboration, or just sharing ideas.

Would any of these times work for you?
{{calendly_link}}

Looking forward to connecting!

{{sender_name}}"""
    },
    {
        "name": "Partnership Pitch",
        "subject": "Partnership opportunity — {{app_name}}",
        "body": """Hi {{developer_name}},

I've been following {{app_name}} and I think there's a genuine opportunity for us to collaborate and grow together.

I work with app developers to help them reach more users and increase revenue — and I think your app is a great fit for what we do.

I'd love to tell you more on a quick call. You can book a time that works for you here:
{{calendly_link}}

No pressure at all — just a quick chat to see if there's a fit.

Best,
{{sender_name}}"""
    },
    {
        "name": "Collaboration Offer",
        "subject": "Loved {{app_name}} — want to explore something together?",
        "body": """Hey {{developer_name}},

Just downloaded {{app_name}} — great work on it!

I'm reaching out because I think we could do something interesting together. I have an audience/network that I think would genuinely benefit from your app, and I'd love to explore a collaboration.

Worth a 20-minute call to explore?
{{calendly_link}}

Either way, keep up the great work!

{{sender_name}}"""
    },
]

def get_templates() -> list[dict]:
    return TEMPLATES

def get_template(name: str) -> dict | None:
    for t in TEMPLATES:
        if t["name"] == name:
            return t
    return None
