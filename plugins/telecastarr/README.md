Telecastarr turns your own movies and shows, and public domain films, into TV-style channels in Dispatcharr, with guide data. Each channel plays around the clock, and everyone who tunes in sees the same thing at the same moment.

- **One show or folder:** a channel that loops everything in it.
- **Smart picks:** 80s movies, family comedies, one actor or one franchise, chosen from your library.
- **Schedules:** cartoons on Saturday morning, sitcoms in the evening.
- **Holiday channels:** on the air only for the season.
- **Public domain films:** from the Internet Archive, NASA, Open Images and the Library of Congress. They play from those sites, and nothing is stored.

## Getting started

1. To use your own files, map your media folder into the Dispatcharr container read-only, for example `/path/to/your/media:/library:ro`. Public domain channels don't need this.
2. Install and enable the plugin, then **restart the Dispatcharr container once**. Channels don't play until you do.
3. In the plugin's settings, write one line per channel under **Channels** and save. Folder paths are the ones inside the container.

   ```
   Tulsa King = /library/TV/Tulsa King
   80s Movies = smart: kind movies; decade 1980s; order shuffle
   Space = nasa: apollo
   ```

   `smart:` lines pick from the folders listed under **Library folders**, such as `/library/Movies`.
4. Press **Preview** to check the lines, then **Apply** to make the channels. Press **Status** to follow the first scan.
5. Refresh the channel list and guide in your TV app.

The [full README](https://github.com/mdisturbed/telecastarr#readme) has the step-by-step install, every option, and what to do [if something doesn't work](https://github.com/mdisturbed/telecastarr#if-something-doesnt-work).

## Good to know

- Your media folders are only ever read.
- Show logos are looked up on TVmaze by the show's title or ID. Turn off **Look up show logos** to stop that.
- Public domain videos carry no age ratings, so look at what a channel holds before you add it to a children's profile.
- Press **Remove** in the plugin before you uninstall it, so that its channels go too.
