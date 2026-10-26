# -*- coding: utf-8 -*-
from flask import Blueprint, request, jsonify
from backend.extensions import db, token_required
from backend.models.notepad import UserNote

notepad_bp = Blueprint('notepad', __name__)

@notepad_bp.route('/sync', methods=['POST'])
@token_required
def sync_notes():
    """
    Syncs notes from the mobile app to the backend.
    Accepts a list of notes. Uses updated_at to handle conflicts.
    """
    current_user_id = request.user_id
    data = request.get_json()
    
    if not data or not isinstance(data.get('notes'), list):
        return jsonify({"success": False, "message": "Geçersiz veri formatı."}), 400
        
    client_notes = data['notes']
    
    print(f"📥 [Notepad Sync] User {current_user_id} sending {len(client_notes)} notes.")
    
    # Get user's existing notes
    existing_notes = UserNote.query.filter_by(user_id=current_user_id).all()
    existing_dict = {n.id: n for n in existing_notes}
    
    synced_ids = []
    
    for c_note in client_notes:
        note_id = c_note.get('id')
        updated_at = c_note.get('updatedAt', 0)
        
        if not note_id:
            continue
            
        synced_ids.append(note_id)
            
        if note_id in existing_dict:
            # Conflict resolution: keep the newest one
            db_note = existing_dict[note_id]
            if updated_at > db_note.updated_at:
                db_note.note_data = c_note
                db_note.updated_at = updated_at
        else:
            # Create new note
            new_note = UserNote(
                id=note_id,
                user_id=current_user_id,
                note_data=c_note,
                updated_at=updated_at
            )
            db.session.add(new_note)
            
    # Process deletions (if client sends a full state, maybe delete missing? 
    # Actually, soft delete is safer. Let's assume client handles its own deletions and we just append/update.
    # If we want a true sync, we should send back the DB notes that the client doesn't have.
    db.session.commit()
    
    print(f"✅ [Notepad Sync] User {current_user_id} notes synced successfully.")
    
    # Return all notes from DB to sync back to client
    all_db_notes = UserNote.query.filter_by(user_id=current_user_id).all()
    server_notes = [n.note_data for n in all_db_notes]
    
    return jsonify({
        "success": True,
        "message": "Notlar başarıyla eşitlendi.",
        "notes": server_notes
    })

@notepad_bp.route('/sync', methods=['GET'])
@token_required
def get_synced_notes():
    """Returns all synced notes for the user"""
    current_user_id = request.user_id
    existing_notes = UserNote.query.filter_by(user_id=current_user_id).all()
    server_notes = [n.note_data for n in existing_notes]
    
    return jsonify({
        "success": True,
        "notes": server_notes
    })
