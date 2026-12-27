# Real-Time Web Chat Application Specification

## Purpose
Describe a real-time web chat application supporting user sign-in, searching for and adding friends, one-on-one direct messaging, creating group chat rooms, and sending messages in group conversations over a single encrypted WebSocket connection.

## External Services
The application depends on three backend services:
- A PostgreSQL database storing user accounts, friend relationships, conversation threads, and message history.
- An Argon2id password-hashing service used to hash passwords on the client before sending login requests.
- A JSON Web Token session service used to create and verify login tokens.

## Network Communication
Client and server talk over a multiplexed TLS-encrypted WebSocket at path `/chat`, using UTF-8 text with NFC normalization and JSON message bodies.

Eight numbered message types travel across the connection:
1. **Message 0x01 (Login Request):** username (text) and hashed password (text).
2. **Message 0x02 (Login Response):** status code (whole number), session token (text), and failure reason (text).
3. **Message 0x03 (Add Friend Request):** search query (text) and session token (text).
4. **Message 0x04 (Add Friend Response):** status code (whole number), matched friend identifier (text), and display name (text).
5. **Message 0x05 (Send Message Request):** conversation thread identifier (text), message text (text), and session token (text).
6. **Message 0x06 (Chat Message):** unique message identifier (text), thread identifier (text), message text (text), and sender identifier (text).
7. **Message 0x07 (Create Group Request):** group name (text) and session token (text).
8. **Message 0x08 (Create Group Response):** status code (whole number) and new thread identifier (text).

Incoming client messages 0x01, 0x03, 0x05, and 0x07 go to the login, add-friend, send-message, and create-group handlers on the server. Outgoing server responses 0x02, 0x04, 0x06, and 0x08 carry login results, friend results, broadcast chat messages, and group creation results.

## Application Rules
1. **When a user submits the sign-in form:** require both a non-blank username and password. Hash the password using the password-hashing service, then send message 0x01 to the server with the username and hashed password.
2. **When the server receives a login request:** look up the account in the database by username. If no account exists, reply with an invalid-credentials login response and stop. If the stored password hash matches the submitted password, mint a new session token, update the user's last-seen timestamp in the database, and reply with a success login response including the token. Otherwise reply with an invalid-credentials response.
3. **When a user submits an add-friend request:** require both a non-blank search query and session token, then send message 0x03 to the server.
4. **When the server receives an add-friend request:** look up the target user in the database. If no matching user exists, reply with a user-not-found response and stop. Otherwise record the friendship in the database using the requester's token and target user's identifier, and reply with a success response containing the friend identifier and display name.
5. **When a user sends a chat message:** require a non-blank thread identifier, non-blank message text, and non-blank session token, then send message 0x05 to the server.
6. **When the server receives a chat message:** verify in the database that the requester's token is allowed to post in that thread. If not allowed, drop the request silently. Otherwise save the message in the database to get a new message identifier, and broadcast message 0x06 containing the message identifier, thread identifier, body, and sender identifier to everyone in the thread.
7. **When a user creates a new group chat:** require both a non-blank group name and session token, then send message 0x07 to the server.
8. **When the server receives a create-group request:** verify the requester's session token, create a new group thread in the database owned by that user, and reply with a success response containing the new thread identifier.

## Application Screens (6 Screens)
1. **Sign-In Screen:** comfortable spacing that tightens to compact on narrow screens, natural top-to-bottom reading and tab order. Centered brand icon and "Messenger" heading; stacked form with a "Username or email" box, a hidden "Password" box, a primary "Sign In" button that submits login, and an "Open messenger" link to the contacts screen. Show a red "Invalid credentials" alert when login fails or a green "Signed in" alert on success.
2. **Contacts Hub Screen:** comfortable spacing that tightens to compact on narrow screens. Header bar with "Messenger" heading, an "Add friend" link, and a "New group chat" link. Below, a "Contacts" heading, a list displaying friends and group threads, a link to open a direct message, and a link to open a group chat.
3. **Add Friend Screen:** comfortable spacing. "Add Friend" heading (heading emphasis level 2), a centered stacked form with a text box labeled "Email or username", a primary button labeled "Add" to submit the search, and a "Back to messenger" link back to the contacts hub. When no user is found, show a red alert reading "User not found"; when added successfully, show a green "Friend added" alert and a "Send message" link straight to the direct message screen.
4. **New Group Chat Screen:** comfortable spacing. "New Group Chat" heading, a form with a "Group name" input, a primary "Create" button, and a "Back to messenger" link. When created successfully, show a green "Group created" alert and an "Open group chat" link to the group conversation screen.
5. **Direct Message Screen:** comfortable spacing that tightens to compact on narrow screens. Header bar with a "Back" link to the contacts hub, the other person's display name, and an online status badge. Scrollable message history area titled "Direct messages", followed by a compose box labeled "Message" and a primary "Send" button.
6. **Group Chat Screen:** comfortable spacing that tightens to compact on narrow screens. Header bar with a "Back" link to the contacts hub, the group name, and a member count badge. Scrollable message history area titled "Group messages", followed by a compose box labeled "Message" and a primary "Send" button.

## Visual Appearance
Provide compact spacing (4-pixel unit, 90% text scale) and comfortable spacing (8-pixel unit, 100% text scale), with three text emphasis levels (body, heading, display). Primary buttons use the main accent color at heading emphasis, destructive buttons use the danger color at heading emphasis, and text inputs use a standard border and inner padding. All screens sit on the primary background color; the sign-in, contacts, add-friend, and new-group screens cap at 60% width, while direct message and group chat screens cap at 70% width.
