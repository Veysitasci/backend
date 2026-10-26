from flask import Blueprint, request

# Import existing handlers from route modules
from backend.routes import activity as activity_module
from backend.routes import user as user_module
from backend.routes import auth as auth_module
from backend.routes import admin as admin_module
from backend.routes import public as public_module
from backend.routes import hatim as hatim_module
from backend.routes import qada as qada_module
from backend.utils.decorators import super_admin_required

compat_bp = Blueprint('compat_bp', __name__, url_prefix='/api')

# --- Events (alias to activities) ---
@compat_bp.route('/events', methods=['GET'])
def events_get():
    return activity_module.get_activities()


@compat_bp.route('/events/<int:activity_id>', methods=['GET'])
def events_get_one(activity_id):
    return activity_module.get_activity(activity_id)


@compat_bp.route('/events/<int:activity_id>/register', methods=['POST'])
def events_register(activity_id):
    return activity_module.register_for_activity(activity_id)


@compat_bp.route('/events/<int:activity_id>/leave', methods=['POST'])
def events_leave(activity_id):
    return activity_module.unregister_from_activity(activity_id)


@compat_bp.route('/events/<int:activity_id>/photos', methods=['POST'])
def events_upload_photos(activity_id):
    return activity_module.upload_activity_photos(activity_id)


@compat_bp.route('/events/<int:activity_id>/photos/<int:photo_index>', methods=['DELETE'])
def events_delete_photo(activity_id, photo_index):
    # NOT: Bu route sadece integer photo_index için eşleşmeli
    # /favorite, /comments gibi path'ler activity_photo_bp'deki route'lar tarafından yakalanmalı
    # activity_photo_bp route'ları daha spesifik olduğu için (4 segment) önce eşleşecek
    # Bu route sadece /events/<id>/photos/<index> formatı için (3 segment)
    return activity_module.delete_activity_photo(activity_id, photo_index)


@compat_bp.route('/events/<int:activity_id>/participants', methods=['GET'])
def events_participants(activity_id):
    return activity_module.get_activity_participants(activity_id)


@compat_bp.route('/events/<int:activity_id>/participants/<int:participant_id>', methods=['DELETE', 'POST'])
def events_remove_participant(activity_id, participant_id):
    # map DELETE (frontend expectation) to admin remove participant handler
    return activity_module.remove_participant(activity_id, participant_id)


# --- Auth aliases (map /api/auth/* -> existing auth handlers) ---
@compat_bp.route('/auth/register', methods=['POST'])
def auth_register():
    return auth_module.register()


@compat_bp.route('/auth/login', methods=['POST'])
def auth_login():
    return auth_module.login()


@compat_bp.route('/auth/verify-email', methods=['GET', 'POST'])
def auth_verify_email():
    return auth_module.verify_email()


@compat_bp.route('/auth/forgot-password', methods=['POST'])
def auth_forgot_password():
    return auth_module.forgot_password()


@compat_bp.route('/auth/reset-password', methods=['POST'])
def auth_reset_password():
    return auth_module.reset_password()


@compat_bp.route('/auth/check-username', methods=['POST'])
def auth_check_username():
    return auth_module.check_username()


# --- Profile aliases (/api/profile/* -> user handlers) ---
@compat_bp.route('/profile/me', methods=['GET'])
def profile_me():
    return user_module.get_current_user()


@compat_bp.route('/profile/update', methods=['PUT'])
def profile_update():
    return user_module.update_user_profile()


@compat_bp.route('/profile/delete-account', methods=['DELETE'])
def profile_delete():
    return user_module.delete_account()


@compat_bp.route('/profile/settings', methods=['GET', 'PUT'])
def profile_settings():
    # No direct handler exists; forward to user get/update if applicable
    if request.method == 'GET':
        return profile_me()
    return profile_update()


# --- Admin aliases (where frontend expects /api/admin/*) ---
@compat_bp.route('/admin/list-admins', methods=['GET'])
@super_admin_required
def admin_list_admins():
    return admin_module.list_admins()


@compat_bp.route('/admin/grant-admin', methods=['POST'])
@super_admin_required
def admin_grant_admin():
    return admin_module.grant_admin()


@compat_bp.route('/admin/revoke-admin', methods=['POST'])
@super_admin_required
def admin_revoke_admin():
    return admin_module.revoke_admin()


@compat_bp.route('/admin/init-super-admin', methods=['POST'])
@super_admin_required
def admin_init_super_admin():
    return admin_module.init_super_admin()


# --- Public content aliases ---
@compat_bp.route('/hadis/kaynaklar', methods=['GET'])
def hadis_kaynaklar():
    return public_module.get_hadis_kaynaklar()


@compat_bp.route('/hadis/get', methods=['GET'])
def hadis_get():
    return public_module.get_hadis()


@compat_bp.route('/translate', methods=['POST'])
def translate():
    return public_module.translate_route()


@compat_bp.route('/dashboard-summary', methods=['GET'])
def dashboard_summary():
    return public_module.dashboard_summary()


@compat_bp.route('/dashboard/content', methods=['GET', 'OPTIONS'])
def dashboard_content():
    return public_module.get_dashboard_content()


@compat_bp.route('/unsubscribe', methods=['GET', 'POST'])
def unsubscribe():
    return public_module.unsubscribe_email()


# --- Hatim aliases ---
@compat_bp.route('/hatims', methods=['GET'])
def hatims_list():
    return hatim_module.get_hatims()


@compat_bp.route('/hatim', methods=['POST'])
def hatim_create():
    return hatim_module.create_hatim()


@compat_bp.route('/hatim/<string:hatim_id>', methods=['GET'])
def hatim_detail(hatim_id):
    return hatim_module.get_hatim_detail(hatim_id)


@compat_bp.route('/hatim/<string:hatim_id>/guest-check', methods=['POST'])
def hatim_guest_check(hatim_id):
    return hatim_module.check_guest_profile(hatim_id)


@compat_bp.route('/hatim/<string:hatim_id>/cuz', methods=['PUT'])
def hatim_update_cuz(hatim_id):
    return hatim_module.update_cuz(hatim_id)


@compat_bp.route('/hatim/<string:hatim_id>', methods=['DELETE'])
def hatim_delete(hatim_id):
    return hatim_module.delete_hatim(hatim_id)


@compat_bp.route('/hatim/<string:hatim_id>/remove-user', methods=['POST'])
def hatim_remove_user(hatim_id):
    return hatim_module.remove_user(hatim_id)


@compat_bp.route('/hatim/<string:hatim_id>/reset', methods=['POST'])
def hatim_reset(hatim_id):
    return hatim_module.reset_hatim(hatim_id)


@compat_bp.route('/user/hatims', methods=['GET'])
def user_hatims():
    return hatim_module.get_user_hatims()


# --- Qada aliases (these routes already use /api prefix in qada module) ---
@compat_bp.route('/user/qada/config', methods=['GET', 'POST', 'PUT', 'DELETE'])
def qada_config():
    if request.method == 'GET':
        return qada_module.get_qada_config()
    if request.method == 'POST':
        return qada_module.save_qada_config()
    if request.method == 'PUT':
        return qada_module.update_qada_config()
    if request.method == 'DELETE':
        return qada_module.delete_qada_config()


@compat_bp.route('/user/qada/daily/<date>', methods=['GET', 'POST'])
def qada_daily(date):
    if request.method == 'GET':
        return qada_module.get_daily_qada(date)
    return qada_module.save_daily_qada(date)


@compat_bp.route('/user/qada/daily/<date>', methods=['POST'])
def qada_daily_post(date):
    return qada_module.save_daily_qada(date)


@compat_bp.route('/user/qada/monthly/<int:year>/<int:month>', methods=['GET'])
def qada_monthly(year, month):
    return qada_module.get_monthly_qada(year, month)


@compat_bp.route('/user/qada/stats', methods=['GET'])
def qada_stats():
    return qada_module.get_qada_stats()


