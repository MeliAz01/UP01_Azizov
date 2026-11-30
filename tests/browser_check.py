from playwright.sync_api import sync_playwright
from pathlib import Path
from fastapi.testclient import TestClient
from server.main import app
base='https://library.test'
with TestClient(app) as c, sync_playwright() as p:
 def request(source,url,options):
  resp=c.request(options.get('method','GET'),url,content=options.get('body'),headers=options.get('headers',{}));return {'status':resp.status_code,'data':resp.json() if resp.content else None}
 def load(page):
  page.expose_binding('backendRequest',request)
  html=Path('client/index.html').read_text().replace('<link rel="stylesheet" href="/static/style.css">','<style>'+Path('client/style.css').read_text()+'</style>').replace('<script src="/static/app.js"></script>','<script>window.fetch=async (url,options={})=>{const r=await window.backendRequest(url,options);return {ok:r.status>=200&&r.status<300,status:r.status,json:async()=>r.data};};</script><script>'+Path('client/app.js').read_text()+'</script>')
  page.set_content(html)
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1280,'height':800},device_scale_factor=1);load(page);page.get_by_text('Работа с каталогом').wait_for(timeout=5000);page.screenshot(path='screenshots/desktop_home.png');page.get_by_role('button',name='Книги',exact=True).click();page.get_by_text('Солярис',exact=True).wait_for();page.screenshot(path='screenshots/desktop_books.png');page.get_by_role('button',name='Отчёты',exact=True).click();page.get_by_text('Скачать DOCX').wait_for();page.screenshot(path='screenshots/desktop_reports.png');page.get_by_role('button',name='Импорт',exact=True).click();page.get_by_text('Загрузка списка книг').wait_for();page.screenshot(path='screenshots/desktop_import.png');
 m=b.new_page(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True);load(m);m.get_by_text('Работа с каталогом').wait_for();m.get_by_role('button',name='Книги',exact=True).click();m.get_by_text('Солярис',exact=True).wait_for();assert m.evaluate('document.documentElement.scrollWidth <= window.innerWidth');m.screenshot(path='screenshots/mobile_list.png');m.locator('article').filter(has_text='Солярис').get_by_role('button',name='Карточка').click();m.get_by_role('heading',name='Карточка записи').wait_for();m.screenshot(path='screenshots/mobile_card.png');m.get_by_role('button',name='Закрыть').click();m.get_by_role('button',name='Добавить книгу').click();m.get_by_role('heading',name='Добавление книги').wait_for();m.screenshot(path='screenshots/mobile_form.png');m.locator('#editForm [name=title]').fill('Проверка мобильной формы');m.locator('#editForm [name=author]').fill('Тестовый автор');m.locator('#editForm [name=genre]').fill('Тест');m.get_by_role('button',name='Сохранить').click();m.get_by_text('Запись сохранена').wait_for();m.get_by_text('Проверка мобильной формы',exact=True).wait_for();assert m.evaluate('document.documentElement.scrollWidth <= window.innerWidth');b.close()
 for book in c.get('/api/books/').json():
  if book['title']=='Проверка мобильной формы':c.delete('/api/books/'+str(book['book_id'])).raise_for_status()
 for name,url in [('catalog.docx','/api/reports/catalog'),('loans.xlsx','/api/reports/loans?start=2000-01-01&end=2099-12-31'),('reader_card.pdf','/api/reports/card/1')]:
  r=c.get(url);r.raise_for_status();Path('reports',name).write_bytes(r.content)
print('Browser check passed: list, card, add, no horizontal overflow.')
