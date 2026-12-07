// CardCord - Created by Ryuto.
el => !el.closest('[role="dialog"], [role="search"], [id^="chat-messages-"], [id^="message-content-"]') && el.isContentEditable && el.getAttribute('aria-disabled')!=='true'
