from openupgradelib import openupgrade


def reset_mail_template(env):
    template = env.ref("api_log_mail.email_template_api_error")
    template.reset_template()


@openupgrade.migrate()
def migrate(env, version):
    reset_mail_template(env)
