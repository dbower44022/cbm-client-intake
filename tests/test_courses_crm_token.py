

def test_the_crm_address_token_fills_and_never_leaks_on_the_public_page():
    """{{training_crm_url}} (12-07-26, the email templates course): the course
    page fills it from Training system CRM address; the Claude page names it."""
    from courses import render as _render

    app = _render.app_sub("https://apps.example.org", {}, "", "https://crm.example.org/")
    assert app("{{training_crm_url}}/#EmailTemplate") == "https://crm.example.org/#EmailTemplate"
    unset = _render.app_sub("", {}, "", "")
    assert "not yet set" in unset("{{training_crm_url}}")
    page = _render.page_sub("https://apps.example.org")
    assert "crm.example.org" not in page("{{training_crm_url}}")
