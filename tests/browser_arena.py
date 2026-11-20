"""Verify the built participant app and the admin console against the local fixture."""

import os

from playwright.sync_api import expect, sync_playwright


BASE = os.environ.get('UI_BASE_URL', 'http://127.0.0.1:5050')


def run():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        player = browser.new_page(viewport={'width': 390, 'height': 844})
        admin = browser.new_page(viewport={'width': 1280, 'height': 900})
        errors = []
        for page in (player, admin):
            page.on('pageerror', lambda error: errors.append(str(error)))

        player.goto(BASE)
        expect(player.get_by_role('heading', name='Cyber Arena')).to_be_visible()
        player.get_by_role('button', name='Enter the Arena').click()
        expect(player.get_by_text('@vitstudent.ac.in')).to_be_visible()
        player.goto(BASE + '/_preview/as/preview-player')
        expect(player.get_by_text('1 of 1 challenges')).to_be_visible()
        expect(player.get_by_role('link', name='Admin')).to_have_count(0)
        assert player.evaluate('document.documentElement.scrollWidth <= innerWidth')
        player.get_by_role('link', name='Open challenge').click()
        expect(player.get_by_role('heading', name='Inspect the request')).to_be_visible()
        player.get_by_role('button', name='Unlock hint').click()
        expect(player.get_by_text('Inspect the response headers.')).to_be_visible()
        player.get_by_role('textbox', name='Flag').fill('CYSCOM{local_preview}')
        player.get_by_role('button', name='Submit flag').click()
        expect(player.get_by_text('Correct flag! Challenge solved! First blood!')).to_be_visible()
        player.get_by_role('link', name='Leaderboard').click()
        expect(player.locator('.arena-own-row')).to_contain_text('preview-player (you)')
        expect(player.locator('.arena-own-row')).to_contain_text('100')
        player.get_by_label('Standings view').select_option('nearby')
        expect(player.locator('.arena-own-row')).to_be_visible()

        admin.goto(BASE + '/_preview/as/preview-admin')
        expect(admin.get_by_role('heading', name='CyberArena dashboard')).to_be_visible()
        expect(admin.locator('html')).to_have_css('--accent', '#39ff88')
        expect(admin.locator('body')).to_have_css('background-color', 'rgb(0, 0, 0)')
        expect(admin.locator('body')).to_have_css('background-image', 'none')
        expect(admin.locator('.technology-background')).to_have_count(0)
        admin.goto(BASE + '/admin/settings')
        admin.get_by_label('Freeze public scoreboard').check()
        admin.get_by_role('button', name='Save Event Configuration').click()
        expect(player.get_by_text('Standings frozen since', exact=False)).to_be_visible(timeout=12000)

        for path in ('challenges', 'challenges/create', 'challenges/1/edit', 'users', 'users/2/activity',
                     'branching', 'notifications', 'hint-logs', 'backups', 'submissions',
                     'ctf-control', 'docker/status', 'docker/settings', 'dynamic-flags'):
            response = admin.goto(BASE + '/admin/' + path)
            assert response.status == 200, path

        player.get_by_role('button', name='Sign out').click()
        expect(player.get_by_role('button', name='Enter the Arena')).to_be_visible()
        assert not errors, errors
        browser.close()
        print('PASS: mobile participant interface, hint and flag submission, live standings, admin theme and pages.')


if __name__ == '__main__':
    run()
