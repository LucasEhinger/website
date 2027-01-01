require 'json'
require 'net/http'
require 'uri'
require 'fileutils'

# Saves a copy of what the club's Flickr account holds when the site is built,
# as _site/search/photos.json: every public photo with its title, description,
# tags, dates and image sizes, and every album with the ids of its photos.
#
# Nothing depends on it being up to date. The photo page (photos.md) asks
# Flickr for the photos and the album list itself, and uses this copy to know
# which photos are in each album that has not changed since, which would
# otherwise take a request per album from every visitor. So any build of the
# site, for whatever reason, is a good time to make it, and there is no need
# to build the site just for this.
#
# Only what changed is fetched. Each build starts from the last copy (the
# local cache, or else the one on the live site), and
#   - one request per 500 photos (flickr.people.getPhotos) brings every
#     public photo's details;
#   - one request per 500 albums (flickr.photosets.getList) gives each
#     album's last-changed time, and only albums that changed since the last
#     copy are asked which photos they hold.
# A build makes at most max_calls requests; albums left over keep their last
# known photos, and the page checks for them itself.
#
# If Flickr cannot be reached, the last copy is written again, or none at
# all, in which case the page asks Flickr for everything.
#
# Settings are under `index:` in _data/photos.yml. FLICKR_INDEX=off skips the
# whole thing, e.g. to work on the site offline.
module FlickrPhotosIndex
  API = 'https://api.flickr.com/services/rest/'.freeze
  CACHE = File.join('.cache', 'flickr-photos.json')
  PHOTOS_FILE = File.join('search', 'photos.json')
  # The image sizes the page uses, by Flickr's extras name and file suffix.
  # (Flickr's "url_l" is the 1024px Large, whose files end in _b.)
  SIZES = { 'url_w' => 'w', 'url_z' => 'z', 'url_c' => 'c', 'url_l' => 'b' }.freeze
  FORMAT = 3

  class OutOfCalls < StandardError; end

  class Builder
    def initialize(cfg)
      @key = cfg.dig('flickr', 'api_key')
      @user = cfg.dig('flickr', 'user_id')
      opts = cfg['index'] || {}
      @max_calls = (opts['max_calls'] || 1500).to_i
      @calls = 0
    end

    attr_reader :calls

    def call(method, params)
      raise OutOfCalls if @calls >= @max_calls
      @calls += 1
      uri = URI(API)
      uri.query = URI.encode_www_form(params.merge(method: method, api_key: @key, format: 'json', nojsoncallback: 1))
      tries = 0
      begin
        res = Net::HTTP.get_response(uri)
        raise "HTTP #{res.code}" unless res.is_a?(Net::HTTPSuccess)
        json = JSON.parse(res.body)
        raise "Flickr: #{json['message']}" unless json['stat'] == 'ok'
        json
      rescue StandardError => e
        tries += 1
        raise e if tries >= 3
        sleep 2 * tries
        retry
      end
    end

    # Every page of a paged Flickr list.
    def all_pages(method, params, key, item)
      out = []
      page = 1
      loop do
        j = call(method, params.merge(per_page: 500, page: page))[key]
        out.concat(j[item])
        break if page >= j['pages'].to_i
        page += 1
      end
      out
    end

    def photo_of(p)
      title = p['title'] == 'dummy name' ? '' : p['title'].to_s # left by some upload tools for an empty title
      # A photo whose file carried no date (a scan, say) gets the upload day
      # as its date taken, flagged as unknown; the page treats it as undated.
      unknown = p['datetakenunknown'].to_s == '1'
      {
        'id' => p['id'], 't' => title, 'd' => p.dig('description', '_content').to_s,
        'g' => p['tags'].to_s, 'dt' => unknown ? '' : p['datetaken'].to_s[0, 10],
        'up' => p['dateupload'].to_i, 's' => p['server'], 'k' => p['secret'],
        'z' => SIZES.select { |extra, _| p[extra] }.values.join
      }.tap do |out|
        # How exact the date is (4 the month, 6 the year, 8 circa), and the
        # full-size original where Flickr offers it; left out when there is none.
        gran = p['datetakengranularity'].to_i
        out['gr'] = gran if gran.positive? && !unknown
        if p['url_o']
          out['o'] = p['url_o']
          out['ow'] = p['width_o'].to_i
          out['oh'] = p['height_o'].to_i
        end
      end
    end

    def build(prev)
      photos = {}
      all_pages('flickr.people.getPhotos', { user_id: @user,
                                             extras: 'media,description,tags,date_taken,date_upload,url_o,' + SIZES.keys.join(',') },
                'photos', 'photo').each { |p| photos[p['id']] = photo_of(p) unless p['media'] == 'video' }

      sets = all_pages('flickr.photosets.getList', { user_id: @user }, 'photosets', 'photoset')
      prev_albums = (prev && prev['albums'] || []).map { |a| [a['id'], a] }.to_h
      albums = sets.map do |s|
        { 'id' => s['id'], 'title' => s.dig('title', '_content').to_s,
          'desc' => s.dig('description', '_content').to_s, 'count' => s['photos'].to_i,
          'updated' => s['date_update'].to_s, 'primary' => s['primary'] }
      end

      # Albums whose photos are already known from the last index keep them.
      stale = albums.reject do |a|
        old = prev_albums[a['id']]
        if old && old['updated'] == a['updated'] && old['count'] == a['count']
          a['ids'] = old['ids']
          true
        end
      end
      fetched = 0
      stale.each do |a|
        begin
          a['ids'] = all_pages('flickr.photosets.getPhotos', { photoset_id: a['id'], user_id: @user, media: 'photos' },
                               'photoset', 'photo').map { |p| p['id'] }
          fetched += 1
        rescue OutOfCalls
          # Out of requests for this build: keep what the last index knew,
          # and mark it so the page fetches this album itself.
          old = prev_albums[a['id']]
          a['ids'] = old ? old['ids'] : []
          a['updated'] = old ? old['updated'] : ''
        end
      end

      albums.each do |a|
        a['ids'] = a['ids'].select { |id| photos[id] }
        a.delete('primary') unless photos[a['primary']]
      end
      [albums, photos, stale.size - fetched]
    end
  end

  def self.read_json(path)
    File.exist?(path) ? JSON.parse(File.read(path)) : nil
  rescue JSON::ParserError
    nil
  end

  def self.fetch_live(url)
    return nil unless url
    res = Net::HTTP.get_response(URI(url))
    res.is_a?(Net::HTTPSuccess) ? JSON.parse(res.body) : nil
  rescue StandardError
    nil
  end

  # The index the site will carry: albums with their photo ids, and photos.
  def self.index(site)
    cfg = site.data['photos'] || {}
    cache_path = File.join(site.source, CACHE)
    cached = read_json(cache_path)
    cached = nil unless cached && cached['format'] == FORMAT

    # While working locally, `jekyll serve` rebuilds on every saved file;
    # reuse an index made in the last hour rather than asking Flickr again.
    max_age = ENV['NETLIFY'] ? 0 : (cfg.dig('index', 'local_max_age_minutes') || 60).to_i * 60
    return cached if cached && Time.now.to_i - cached['at'].to_i < max_age

    prev = cached || begin
      # The live site's copy lists the photos; here they are kept by id.
      live = fetch_live(cfg.dig('index', 'live_url'))
      if live && live['format'] == FORMAT
        live['photos'] = live['photos'].map { |p| [p['id'], p] }.to_h
        live
      end
    end
    builder = Builder.new(cfg)
    begin
      albums, photos, left = builder.build(prev)
    rescue StandardError => e
      Jekyll.logger.warn 'Photo index:', "Flickr could not be reached (#{e.message}); #{prev ? 'keeping the last index' : 'the page will ask Flickr directly'}."
      return prev
    end
    Jekyll.logger.info 'Photo index:', "#{photos.size} photos in #{albums.size} albums, #{builder.calls} Flickr requests" +
                                       (left.positive? ? ", #{left} albums left for the next build" : '')
    idx = { 'format' => FORMAT, 'at' => Time.now.to_i, 'albums' => albums, 'photos' => photos }
    FileUtils.mkdir_p(File.dirname(cache_path))
    File.write(cache_path, JSON.generate(idx))
    idx
  end

  def self.photos_file(idx)
    albums = idx['albums'].map { |a| a.slice('id', 'updated', 'count', 'ids', 'primary', 'title', 'desc') }
    photos = idx['photos'].values.sort_by { |p| -p['up'] }
    { 'format' => FORMAT, 'at' => idx['at'], 'albums' => albums, 'photos' => photos }
  end
end

Jekyll::Hooks.register :site, :post_write do |site|
  next if ENV['FLICKR_INDEX'] == 'off'
  cfg = site.data['photos'] || {}
  next unless cfg.dig('flickr', 'api_key')
  idx = FlickrPhotosIndex.index(site)
  next unless idx
  dest = File.join(site.dest, FlickrPhotosIndex::PHOTOS_FILE)
  FileUtils.mkdir_p(File.dirname(dest))
  File.write(dest, JSON.generate(FlickrPhotosIndex.photos_file(idx)))
end
