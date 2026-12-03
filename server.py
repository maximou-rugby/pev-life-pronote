from flask import Flask, request, jsonify
import pronotepy
import os
import json
from datetime import datetime, timedelta

app = Flask(__name__)

@app.after_request
def after_request(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'POST, GET, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    response.headers['Access-Control-Max-Age'] = '3600'
    return response

@app.route('/api/pronote', methods=['POST', 'OPTIONS'])
def pronote():
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        d = request.json or {}
        url = d.get('url', '').strip()
        username = d.get('username', '').strip()
        password = d.get('password', '')
        token = d.get('token', '') or d.get('cookies', '')
        loginState = d.get('loginState', '')

        # ✅ FIX 3 : Parser loginState pour extraire nextTimeToken
        if token and loginState:
            try:
                ls = json.loads(loginState)
                nextTimeToken = ls.get('navigator', {}).get('nextTimeToken', '')
                username_from_ls = ls.get('navigator', {}).get('username', '') or username
                
                if not nextTimeToken:
                    return jsonify({'error': 'nextTimeToken manquant dans loginState'}), 400
                
                # Utiliser token_login avec le nextTimeToken
                client = pronotepy.Client.token_login(
                    url, username=username_from_ls, token=nextTimeToken
                )
            except json.JSONDecodeError:
                return jsonify({'error': 'loginState JSON invalide'}), 400
        elif token:
            # Fallback : utiliser le token directement (cookies)
            client = pronotepy.Client.token_login(
                url, username=username or 'eleve', token=token
            )
        else:
            # Mode manuel (backup)
            if not url or not username or not password:
                return jsonify({'error': 'Paramètres manquants'}), 400
            client = pronotepy.Client(url, username=username, password=password)

        periodes = []
        try:
            for p in client.periods:
                notes_periode = []
                try:
                    for g in p.grades:
                        notes_periode.append({
                            'matiere': g.subject.name if g.subject else 'Matière',
                            'note': g.grade,
                            'sur': g.out_of if g.out_of else 20,
                            'date': g.date.strftime('%Y-%m-%d') if g.date else '',
                            'coefficient': g.coefficient if g.coefficient else 1,
                            'moyenne_classe': g.average if g.average else None
                        })
                except Exception as e:
                    print('notes periode error:', e)

                moyennes_matiere = []
                try:
                    for m in p.averages:
                        moyennes_matiere.append({
                            'matiere': m.subject.name if m.subject else 'Matière',
                            'moyenne_eleve': m.student if m.student else None,
                            'moyenne_classe': m.class_average if m.class_average else None
                        })
                except Exception as e:
                    print('moyennes matiere error:', e)

                periodes.append({
                    'nom': p.name,
                    'moyenne_generale': p.overall_average if p.overall_average else None,
                    'moyenne_classe': p.class_average if p.class_average else None,
                    'notes': notes_periode,
                    'moyennes_matiere': moyennes_matiere
                })
        except Exception as e:
            print('periodes error:', e)

        devoirs = []
        try:
            start = datetime(datetime.today().year, 9, 1).date()
            end = datetime(datetime.today().year + 1, 7, 1).date()
            for h in client.homework(start, end):
                devoirs.append({
                    'matiere': h.subject.name if h.subject else 'Matière',
                    'contenu': h.content if h.content else 'Devoir',
                    'pour': h.date.strftime('%Y-%m-%d') if h.date else '',
                    'fait': h.done if hasattr(h, 'done') else False
                })
        except Exception as e:
            print('devoirs error:', e)

        edt = []
        try:
            start = datetime(datetime.today().year, 9, 1)
            end = datetime(datetime.today().year + 1, 7, 1)
            for c in client.lessons(start, end):
                profs = ', '.join([t.name for t in c.teachers]) if c.teachers else '?'
                salles = ', '.join([r.name for r in c.rooms]) if c.rooms else '?'
                heure = ''
                if c.start and c.end:
                    heure = c.start.strftime('%Hh%M') + '-' + c.end.strftime('%Hh%M')
                edt.append({
                    'jour': c.start.strftime('%A') if c.start else '',
                    'date': c.start.strftime('%Y-%m-%d') if c.start else '',
                    'heure': heure,
                    'matiere': c.subject.name if c.subject else 'Cours',
                    'prof': profs,
                    'salle': salles,
                    'annule': c.is_cancelled if hasattr(c, 'is_cancelled') else False
                })
        except Exception as e:
            print('edt error:', e)

        cahier = []
        try:
            start = datetime(datetime.today().year, 9, 1)
            end = datetime(datetime.today().year + 1, 7, 1)
            for c in client.contents(start, end):
                cahier.append({
                    'matiere': c.subject.name if c.subject else 'Matière',
                    'date': c.date.strftime('%Y-%m-%d') if c.date else '',
                    'contenu': c.content if c.content else '',
                    'fichiers': [f.name for f in c.files] if hasattr(c, 'files') else []
                })
        except Exception as e:
            print('cahier error:', e)

        absences = []
        try:
            for a in client.absences():
                absences.append({
                    'date': a.date.strftime('%Y-%m-%d') if a.date else '',
                    'heures': a.hours if hasattr(a, 'hours') else 0,
                    'justifiee': a.justified if hasattr(a, 'justified') else False,
                    'raison': a.reason if hasattr(a, 'reason') else ''
                })
        except Exception as e:
            print('absences error:', e)

        punitions = []
        try:
            for p in client.punishments():
                punitions.append({
                    'date': p.date.strftime('%Y-%m-%d') if p.date else '',
                    'nature': p.nature if hasattr(p, 'nature') else '',
                    'raison': p.reason if hasattr(p, 'reason') else '',
                    'duree': p.duration if hasattr(p, 'duration') else ''
                })
        except Exception as e:
            print('punitions error:', e)

        menus = []
        try:
            start = datetime(datetime.today().year, 9, 1).date()
            end = datetime(datetime.today().year + 1, 7, 1).date()
            for m in client.menus(start, end):
                menus.append({
                    'date': m.date.strftime('%Y-%m-%d') if m.date else '',
                    'plat': m.first_meal if hasattr(m, 'first_meal') else '',
                    'dessert': m.second_meal if hasattr(m, 'second_meal') else ''
                })
        except Exception as e:
            print('menus error:', e)

        actualites = []
        try:
            for n in client.news():
                actualites.append({
                    'titre': n.title if hasattr(n, 'title') else '',
                    'contenu': n.content if hasattr(n, 'content') else '',
                    'date': n.start_date.strftime('%Y-%m-%d') if hasattr(n, 'start_date') and n.start_date else ''
                })
        except Exception as e:
            print('actualites error:', e)

        return jsonify({
            'success': True,
            'data': {
                'periodes': periodes,
                'devoirs': devoirs,
                'emploi_du_temps': edt,
                'cahier_de_textes': cahier,
                'absences': absences,
                'punitions': punitions,
                'menus_cantine': menus,
                'actualites': actualites
            }
        })

    except pronotepy.LoginFailed:
        return jsonify({'error': 'Identifiants incorrects'}), 401
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/')
def ok():
    return jsonify({'message': 'Serveur Pronote PEV LIFE actif ✅'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print('🚀 http://localhost:' + str(port))
    app.run(host='0.0.0.0', port=port)