# 🌌 Alter Shop: AutoBuy Bot
### ✦ By Shivam / Alter Devs ✦

## 1. Create the bot
1. Open discord.com/developers/applications > **New Application** (use your own account,
   because that makes you the bot owner).
2. **Bot** tab: turn on **Message Content Intent**, then **Reset Token** and copy it.
3. **OAuth2 > URL Generator**: tick `bot`, then these permissions: View Channels,
   Send Messages, Embed Links, Attach Files, Read Message History,
   Manage Channels, Manage Roles. Open the link to invite it.

## 2. Run it (Python 3.10 or newer)
1. Rename `.env.example` to `.env` and paste your token in it.
2. Windows: double-click `start.bat`. Linux or Termux: `sh start.sh`.

## 3. Set up your shop (in Discord)
```
!setupi yourname@upi Alter Devs
!addproduct "Logo Design" 99 1 10 🎨
!setlog #sales-log
!shop
```
Want your own QR image? Send `!setqr` with the image attached.

## Emojis
The red-black emojis in `assets/emojis` upload to your bot on first start. Nothing to do.

## Order flow
Buyer picks a product > private ticket opens > you press **Approve** > QR appears >
"Payment successful?" > you press **Yes** > receipt is sent. Deliver the product,
then type `!close`.

**Always check your bank or UPI app before pressing Yes.** Screenshots can be faked.

## Commands
Type `!help`. Tag the bot to see its card. Change the prefix with `!setprefix ?`.

## Keep safe
Never share `.env`. Back up the `data` folder, which holds your products and orders.
