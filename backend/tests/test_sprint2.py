"""Integration tests: Sprint 2 admin preview/restore and durable orders."""
from io import BytesIO
from pathlib import Path
import sys
import time
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from openpyxl import Workbook

BACKEND=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BACKEND))
import app as backend
from db import engine_for_url, get_engine
from models import CallbackOrder


def xlsx(price=40000):
    wb=Workbook(); ws=wb.active; ws.append(['Арматура',None])
    for i in range(12):ws.append([f'Арматура A500C {i+10}',price+i])
    raw=BytesIO();wb.save(raw);return raw.getvalue()


@pytest.fixture
def api(tmp_path, monkeypatch):
    db_file=tmp_path/'db.sqlite3';url='sqlite:///'+str(db_file)
    monkeypatch.setenv('DATABASE_URL',url)
    monkeypatch.setattr(backend,'INCOMING',tmp_path/'incoming');backend.INCOMING.mkdir()
    monkeypatch.setattr(backend,'PREVIEWS',backend.INCOMING/'.previews');backend.PREVIEWS.mkdir()
    monkeypatch.setattr(backend,'BACKUPS',tmp_path/'backups')
    monkeypatch.setattr(backend,'PRICES_JSON',tmp_path/'prices.json')
    backend._preview_tokens.clear();backend._sessions.clear()
    monkeypatch.setattr(backend,'SMTP_HOST','')
    cfg=Config(str(BACKEND/'alembic.ini'))
    command.upgrade(cfg,'head')
    with TestClient(backend.app) as client:
        token='test-session'
        backend._sessions[token]={'exp':time.time()+900,'last':time.time()}
        client.cookies.set('metek_session',token)
        yield client
    engine_for_url(url).dispose();engine_for_url.cache_clear()


def submit(client,route,data=None,files=None):
    return client.post(route,data=data,files=files,headers={'origin':'http://testserver'})


def test_preview_publish_restore_and_legacy_api(api):
    # Preview must not modify database.
    response=submit(api,'/upload/preview',files={'file':('price.xlsx',xlsx(50000),
              'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')})
    assert response.status_code==200,response.text
    token=response.json()['token']
    assert response.json()['stats']=={'categories':1,'products':12,'priced':12}
    assert api.get('/api/catalog-data').json()['groups']==[]
    r=submit(api,'/upload/file',data={'token':token})
    assert r.status_code==200,r.text
    assert api.get('/api/catalog-data').json()['groups'][0]['items'][0]['price']==50000
    assert api.get('/prices.json').json()['groups'][0]['items'][0]['price']==50000
    assert submit(api,'/upload/file',data={'token':token}).status_code==400

    second=submit(api,'/upload/preview',files={'file':('price.xlsx',xlsx(60000),'application/octet-stream')})
    assert second.json()['changes']['price_changed']==12
    r=submit(api,'/upload/file',data={'token':second.json()['token']})
    assert r.status_code==200,r.text
    versions=api.get('/upload/list').json()['versions']
    assert len(versions)==2
    assert sum(v['current'] for v in versions)==1
    old=next(v['name'] for v in versions if not v['current'])
    r=submit(api,'/upload/restore',data={'name':old})
    assert r.status_code==200,r.text
    assert api.get('/katalog/armatura').status_code==200
    assert api.get('/api/catalog-data').json()['groups'][0]['items'][0]['price']==50000
    versions=api.get('/upload/list').json()['versions']
    assert next(v['name'] for v in versions if v['current'])==old


def test_bad_file_and_bad_restore_leave_catalog(api):
    ok=submit(api,'/upload/preview',files={'file':('good.xlsx',xlsx(),'application/octet-stream')})
    assert submit(api,'/upload/file',data={'token':ok.json()['token']}).status_code==200
    r=submit(api,'/upload/preview',files={'file':('bad.xlsx',b'not a real workbook','application/octet-stream')})
    assert r.status_code==400
    assert submit(api,'/upload/restore',data={'name':'../../fake.xlsx'}).status_code==404
    old=api.get('/api/catalog-data').json()
    current=backend._price_files(backend.INCOMING)[0]
    current.write_bytes(b'corrupted')
    assert submit(api,'/upload/restore',data={'name':current.name}).status_code==400
    assert api.get('/api/catalog-data').json()==old


def test_versions_retained_at_five(api):
    for i in range(7):
        p=submit(api,'/upload/preview',files={'file':(f'v{i}.xlsx',xlsx(30000+i),'application/octet-stream')})
        assert p.status_code==200,p.text
        assert submit(api,'/upload/file',data={'token':p.json()['token']}).status_code==200
    assert len(api.get('/upload/list').json()['versions'])==5


def test_callback_persists_despite_smtp_error(api,monkeypatch):
    monkeypatch.setattr(backend,'SMTP_HOST','smtp.example.org')
    monkeypatch.setattr(backend,'SMTP_USER','smtp-user')
    monkeypatch.setattr(backend,'SMTP_PASS','password')
    monkeypatch.setattr(backend,'MAIL_TO',['recipient@example.org'])
    def fail(*args):raise OSError('mail down')
    monkeypatch.setattr(backend,'_send_order_mail',fail)
    r=submit(api,'/api/callback',data=None) # missing JSON
    assert r.status_code==422
    r=api.post('/api/callback',json={'name':'Иван','phone':'+7 900 123-45-67'},headers={'origin':'http://testserver'})
    assert r.status_code==200,r.text
    assert r.json()['ok'] and not r.json()['mail_sent']
    with Session(get_engine()) as s:
        o=s.scalar(select(CallbackOrder));assert o.name=='Иван' and o.mail_status=='failed'
    assert api.get('/upload/orders').json()['orders'][0]['phone']=='+79001234567'
    api.cookies.clear()
    assert api.get('/upload/orders').status_code==401
    assert api.get('/upload/list').status_code==401
    assert api.post('/upload/restore',data={'name':'x.xlsx'}).status_code==403


def test_callback_success_and_bad_input(api,monkeypatch):
    monkeypatch.setattr(backend,'SMTP_HOST','smtp.example.org')
    monkeypatch.setattr(backend,'SMTP_USER','smtp-user')
    monkeypatch.setattr(backend,'SMTP_PASS','password')
    monkeypatch.setattr(backend,'MAIL_TO',['recipient@example.org'])
    monkeypatch.setattr(backend,'_send_order_mail',lambda *args:None)
    r=api.post('/api/callback',json={'name':'Анна','phone':'89005554433'},headers={'origin':'http://testserver'})
    assert r.status_code==200 and r.json()['mail_sent']
    with Session(get_engine()) as s:
        assert s.scalar(select(CallbackOrder)).mail_status=='sent'
    bad=api.post('/api/callback',json={'name':'x','phone':'123'},headers={'origin':'http://testserver'})
    assert bad.status_code==422
    with Session(get_engine()) as s:
        assert len(s.scalars(select(CallbackOrder)).all())==1


def test_preview_is_bound_to_session_and_expires(api):
    p=submit(api,'/upload/preview',files={'file':('private.xlsx',xlsx(),'application/octet-stream')})
    token=p.json()['token']
    backend._sessions['other']={'exp':time.time()+900,'last':time.time()}
    api.cookies.set('metek_session','other')
    assert submit(api,'/upload/file',data={'token':token}).status_code==400
    api.cookies.set('metek_session','test-session')
    backend._preview_tokens[token]['exp']=time.time()-1
    assert submit(api,'/upload/file',data={'token':token}).status_code==400
    assert api.get('/api/catalog-data').json()['groups']==[]


def test_sql_error_rolls_back_and_does_not_store_version(api,monkeypatch):
    ok=submit(api,'/upload/preview',files={'file':('initial.xlsx',xlsx(51000),'application/octet-stream')})
    assert submit(api,'/upload/file',data={'token':ok.json()['token']}).status_code==200
    before=api.get('/prices.json').json()
    count=len(backend._price_files(backend.INCOMING))
    preview=submit(api,'/upload/preview',files={'file':('badcommit.xlsx',xlsx(90000),'application/octet-stream')})
    assert preview.status_code==200
    def fail(_data):raise RuntimeError('simulated outage')
    monkeypatch.setattr(backend,'_publish_to_database',fail)
    r=submit(api,'/upload/file',data={'token':preview.json()['token']})
    assert r.status_code==503
    assert api.get('/prices.json').json()==before
    assert len(backend._price_files(backend.INCOMING))==count


def test_preview_requires_auth_and_origin(api):
    api.cookies.clear()
    r=submit(api,'/upload/preview',files={'file':('foo.xlsx',xlsx(),'application/octet-stream')})
    assert r.status_code==401
    r=api.post('/upload/preview',files={'file':('foo.xlsx',xlsx(),'application/octet-stream')})
    assert r.status_code==403


def test_checkout_html_has_preview_and_order_ui(api):
    r=api.get('/upload')
    assert r.status_code==200
    assert 'Предпросмотр' in r.text and 'Восстановить' in r.text
    assert 'Заявки клиентов' in r.text
