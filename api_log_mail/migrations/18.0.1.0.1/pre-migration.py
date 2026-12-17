from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    xmlid_renames = [
        (
            "api_log_mail.email_template_fastapi_error",
            "api_log_mail.email_template_api_error",
        ),
    ]
    openupgrade.rename_xmlids(env.cr, xmlid_renames)
