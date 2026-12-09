app_name = "ain_motabaq"
app_title = "Ain Motabaq Mobile Platform"
app_publisher = "YSMO Development Team"
app_description = "Ain Motabaq Mobile Platform for Consumer Protection, Product Conformity, Reports and Complaints"
app_email = "dev@ysmo.gov.ye"
app_license = "mit"

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/ain_motabaq/css/ain_motabaq.css"
# app_include_js = "/assets/ain_motabaq/js/ain_motabaq.js"

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------
scheduler_events = {
	"daily": [
		"ain_motabaq.services.auth_service.clean_expired_sessions"
	]
}

# User Data Protection & Fixtures
# --------------------
# Installation & Migration Handlers
# --------------------------------
after_install = "ain_motabaq.setup.after_install"
after_migrate = "ain_motabaq.setup.after_migrate"

# Authentication Hooks
# --------------------
auth_hooks = [
	"ain_motabaq.services.auth_service.validate_bearer_token"
]

