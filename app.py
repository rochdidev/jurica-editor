from flask import Flask, render_template, request, redirect, url_for, jsonify, Response, flash
import psycopg2
from psycopg2.extras import RealDictCursor
import config

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.debug = config.DEBUG

# Fonction de connexion à la base de données
def get_db_connection():
    return psycopg2.connect(
        host=config.DATABASE_CONFIG['host'],
        database=config.DATABASE_CONFIG['database'],
        user=config.DATABASE_CONFIG['user'],
        password=config.DATABASE_CONFIG['password'],
        port=config.DATABASE_CONFIG['port'],
        cursor_factory=RealDictCursor
    )

# Route 1 : Page d'accueil
@app.route('/')
def home():
    return render_template('index.html')

# Route 2 : Page de filtres
@app.route('/filter')
def filter_page():
    return render_template('filter.html')

# Route 3 : Liste des enregistrements (avec filtres)
@app.route('/list')
def list_records():
    # Récupération des paramètres de filtrage
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    tagged = request.args.get('tagged')
    rochdi = request.args.get('rochdi')
    star = request.args.get('star')
    okog = request.args.get('okog')
    okogc = request.args.get('okogc')
    ancien = request.args.get('ancien')
    numx = request.args.get('numx')
    source = request.args.get('source')
    nomfic = request.args.get('nomfic')
    
    # Construction de la requête SQL
    query = 'SELECT "IDjurimeta", nomfic, datx, numx, date_decision, source, tagged, rochdi, star, okog, okogc, ancien FROM jurimeta WHERE 1=1'
    params = []
    
    # Filtrage par dates
    if date_from:
        query += ' AND date_decision >= %s'
        params.append(date_from)
    if date_to:
        query += ' AND date_decision <= %s'
        params.append(date_to)
    
    # Filtrage par checkboxes (uniquement si cochées)
    if tagged:
        query += ' AND tagged = true'
    if rochdi:
        query += ' AND rochdi = true'
    if star:
        query += ' AND star = true'
    if okog:
        query += ' AND okog = true'
    if okogc:
        query += ' AND okogc = true'
    if ancien:
        query += ' AND ancien = true'
    
    # Filtrage par texte
    if numx:
        # MODIFICATION: Recherche exacte pour numx au lieu de ILIKE
        query += ' AND numx = %s'
        params.append(numx)
    if source:
        query += ' AND source ILIKE %s'
        params.append(f'%{source}%')
    if nomfic:
        query += ' AND nomfic ILIKE %s'
        params.append(f'%{nomfic}%')
    
    # Pagination
    page = int(request.args.get('page', 1))
    per_page = 20
    offset = (page - 1) * per_page
    
    query += ' ORDER BY date_decision DESC LIMIT %s OFFSET %s'
    params.extend([per_page, offset])
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        records = cursor.fetchall()
        
        # Compter le total pour la pagination
        count_query = query.replace('SELECT "IDjurimeta", nomfic, datx, numx, date_decision, source, tagged, rochdi, star, okog, okogc, ancien', 'SELECT COUNT(*)')
        count_query = count_query.replace('ORDER BY date_decision DESC LIMIT %s OFFSET %s', '')
        cursor.execute(count_query, params[:-2])  # Enlever LIMIT et OFFSET des paramètres
        total_records = cursor.fetchone()['count']
        
        cursor.close()
        conn.close()
        
        # Calculs de pagination
        total_pages = (total_records + per_page - 1) // per_page
        
        # Créer les paramètres pour la pagination (sans 'page')
        filter_params = {k: v for k, v in request.args.items() if k != 'page' and v}
        
        return render_template('list.html', 
                             records=records, 
                             page=page, 
                             total_pages=total_pages,
                             total_records=total_records,
                             filter_params=filter_params)
    except Exception as e:
        return f"خطأ في قاعدة البيانات: {str(e)}"

# Route 4 : Visualisation d'un enregistrement
@app.route('/view/<record_id>')
def view_record(record_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM jurimeta WHERE "IDjurimeta" = %s', [record_id])
        record = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if record:
            return render_template('view.html', record=record)
        else:
            return "السجل غير موجود", 404
    except Exception as e:
        return f"خطأ في قاعدة البيانات: {str(e)}"

# Route 5 : Édition d'un enregistrement
@app.route('/edit/<record_id>')
def edit_record(record_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM jurimeta WHERE "IDjurimeta" = %s', [record_id])
        record = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if record:
            return render_template('edit.html', record=record)
        else:
            return "السجل غير موجود", 404
    except Exception as e:
        return f"خطأ في قاعدة البيانات: {str(e)}"

# Route 6 : Sauvegarde des modifications
@app.route('/save/<record_id>', methods=['POST'])
def save_record(record_id):
    try:
        # Récupération des données du formulaire
        data = request.form
        
        # Construction de la requête UPDATE (sans UUID)
        update_fields = []
        params = []
        
        # Champs de texte
        text_fields = ['numx', 'source', 'jworld', 'motcles', 
                      'tagcourt', 'tagflash', 'textbrut', 'polynum']
        
        for field in text_fields:
            if field in data:
                update_fields.append(f'{field} = %s')
                params.append(data[field])
        
        # Champs de date
        if 'date_decision' in data and data['date_decision']:
            update_fields.append('date_decision = %s')
            params.append(data['date_decision'])
        
        # Champs boolean
        boolean_fields = ['publie', 'tagged', 'rochdi', 'star', 'okog', 'okogc', 'ancien', 'pleniere']
        
        for field in boolean_fields:
            # Si la case est cochée, elle sera dans data, sinon False
            value = field in data
            update_fields.append(f'{field} = %s')
            params.append(value)
        
        # Ajouter l'ID à la fin pour la clause WHERE
        params.append(record_id)
        
        # Exécuter la requête
        query = f'UPDATE jurimeta SET {", ".join(update_fields)} WHERE "IDjurimeta" = %s'
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('تم حفظ التعديلات بنجاح!', 'success')
        return redirect(url_for('view_record', record_id=record_id))
        
    except Exception as e:
        flash(f'خطأ في الحفظ: {str(e)}', 'error')
        return redirect(url_for('edit_record', record_id=record_id))

# Route 7 : Page de statistiques
@app.route('/stats')
def statistics():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Statistiques générales
        cursor.execute("SELECT COUNT(*) as total FROM jurimeta")
        total_records = cursor.fetchone()['total']
        
        # Statistiques par critères principaux
        cursor.execute("SELECT COUNT(*) as count FROM jurimeta WHERE tagged = true")
        tagged_count = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM jurimeta WHERE rochdi = true")
        rochdi_count = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM jurimeta WHERE star = true")
        star_count = cursor.fetchone()['count']
        
        # Statistiques OCR
        cursor.execute("SELECT COUNT(*) as count FROM jurimeta WHERE okog = true")
        okog_count = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM jurimeta WHERE okogc = true")
        okogc_count = cursor.fetchone()['count']
        
        # Statistiques autres
        cursor.execute("SELECT COUNT(*) as count FROM jurimeta WHERE ancien = true")
        ancien_count = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM jurimeta WHERE pleniere = true")
        pleniere_count = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM jurimeta WHERE publie = true")
        publie_count = cursor.fetchone()['count']
        
        # Statistiques par source (top 5)
        cursor.execute("""
            SELECT source, COUNT(*) as count 
            FROM jurimeta 
            WHERE source IS NOT NULL AND source != '' 
            GROUP BY source 
            ORDER BY count DESC 
            LIMIT 5
        """)
        top_sources = cursor.fetchall()
        
        # Statistiques par année
        cursor.execute("""
            SELECT EXTRACT(YEAR FROM date_decision) as year, COUNT(*) as count 
            FROM jurimeta 
            WHERE date_decision IS NOT NULL 
            GROUP BY EXTRACT(YEAR FROM date_decision) 
            ORDER BY year DESC 
            LIMIT 10
        """)
        years_stats = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        # Calculs des pourcentages
        tagged_percent = round((tagged_count / total_records) * 100, 1) if total_records > 0 else 0
        rochdi_percent = round((rochdi_count / total_records) * 100, 1) if total_records > 0 else 0
        star_percent = round((star_count / total_records) * 100, 1) if total_records > 0 else 0
        okog_percent = round((okog_count / total_records) * 100, 1) if total_records > 0 else 0
        okogc_percent = round((okogc_count / total_records) * 100, 1) if total_records > 0 else 0
        ancien_percent = round((ancien_count / total_records) * 100, 1) if total_records > 0 else 0
        pleniere_percent = round((pleniere_count / total_records) * 100, 1) if total_records > 0 else 0
        publie_percent = round((publie_count / total_records) * 100, 1) if total_records > 0 else 0
        
        return render_template('stats.html',
                             total_records=total_records,
                             tagged_count=tagged_count,
                             tagged_percent=tagged_percent,
                             rochdi_count=rochdi_count,
                             rochdi_percent=rochdi_percent,
                             star_count=star_count,
                             star_percent=star_percent,
                             okog_count=okog_count,
                             okog_percent=okog_percent,
                             okogc_count=okogc_count,
                             okogc_percent=okogc_percent,
                             ancien_count=ancien_count,
                             ancien_percent=ancien_percent,
                             pleniere_count=pleniere_count,
                             pleniere_percent=pleniere_percent,
                             publie_count=publie_count,
                             publie_percent=publie_percent,
                             top_sources=top_sources,
                             years_stats=years_stats)
        
    except Exception as e:
        return f"خطأ في حساب الإحصائيات: {str(e)}"

# Route 8 : API pour récupérer PDF
@app.route('/pdf/<record_id>')
def get_pdf(record_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT epdf FROM jurimeta WHERE "IDjurimeta" = %s', [record_id])
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if result and result['epdf']:
            return Response(result['epdf'], mimetype='application/pdf')
        else:
            return "PDF غير موجود", 404
    except Exception as e:
        return f"خطأ: {str(e)}"

# Test de connexion à la base de données
@app.route('/test-db')
def test_db():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as total FROM jurimeta;")
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        return f"✅ Connexion réussie ! Total enregistrements: {result['total']}"
    except Exception as e:
        return f"❌ Erreur de connexion: {str(e)}"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
