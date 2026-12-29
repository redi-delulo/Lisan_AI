# Adds the iPhone screen-sharing extension (ios/ScreenShare) to the Xcode project.
#
# Run on a Mac (Codemagic does this when IOS_SCREEN_SHARE=true), from mobile/ios, after `flutter pub get`:
#
#     ruby scripts/add_screen_share.rb
#
# It is not part of the committed project, so normal builds work without the Apple setup it needs:
# an App Group "group.com.meliqtech.lisanAi" on both the app ID and a new app ID
# "com.meliqtech.lisanAi.broadcast", and App Store profiles for both (docs/VIDEO_LESSONS.md).
# Running it twice changes nothing the second time.
require 'xcodeproj'

APP_GROUP = 'group.com.meliqtech.lisanAi'
EXT_NAME = 'ScreenShare'
EXT_BUNDLE = 'com.meliqtech.lisanAi.broadcast'
SOURCES = %w[SampleHandler.swift SampleUploader.swift SocketConnection.swift DarwinNotificationCenter.swift Atomic.swift]

dir = File.expand_path('..', __dir__)
project_path = File.join(dir, 'Runner.xcodeproj')
project = Xcodeproj::Project.open(project_path)
app = project.targets.find { |t| t.name == 'Runner' } or abort('Runner target not found')

if project.targets.any? { |t| t.name == EXT_NAME }
  puts "#{EXT_NAME} is already in the project."
  exit 0
end

# The app and the extension must carry the same version and build number (App Store rule).
version = File.read(File.join(dir, '..', 'pubspec.yaml'))[/^version:\s*([^\s]+)/, 1] or abort('version not found in pubspec.yaml')
name, build = version.split('+')
build = ENV['PROJECT_BUILD_NUMBER'] || ENV['BUILD_NUMBER'] || build || '1'

ext = project.new_target(:app_extension, EXT_NAME, :ios, '15.0', nil, :swift)
group = project.main_group.find_subpath(EXT_NAME, true)
group.set_source_tree('<group>')
group.set_path(EXT_NAME)
ext.add_file_references(SOURCES.map { |f| group.new_reference(f) })
group.new_reference('Info.plist')
group.new_reference("#{EXT_NAME}.entitlements")
ext.add_system_framework('ReplayKit')

team = app.build_configurations.map { |c| c.build_settings['DEVELOPMENT_TEAM'] }.compact.first
ext.build_configurations.each do |c|
  s = c.build_settings
  s['PRODUCT_NAME'] = '$(TARGET_NAME)'
  s['PRODUCT_BUNDLE_IDENTIFIER'] = EXT_BUNDLE
  s['INFOPLIST_FILE'] = "#{EXT_NAME}/Info.plist"
  s['CODE_SIGN_ENTITLEMENTS'] = "#{EXT_NAME}/#{EXT_NAME}.entitlements"
  s['CODE_SIGN_STYLE'] = 'Automatic'
  s['DEVELOPMENT_TEAM'] = team if team
  s['SWIFT_VERSION'] = '5.0'
  s['IPHONEOS_DEPLOYMENT_TARGET'] = '15.0'
  s['TARGETED_DEVICE_FAMILY'] = '1,2'
  s['SKIP_INSTALL'] = 'YES'
  s['APPLICATION_EXTENSION_API_ONLY'] = 'YES'
  s['MARKETING_VERSION'] = name
  s['CURRENT_PROJECT_VERSION'] = build
  s['LD_RUNPATH_SEARCH_PATHS'] = ['$(inherited)', '@executable_path/Frameworks', '@executable_path/../../Frameworks']
end

# Ship the extension inside the app. The copy step must run before Flutter's "Thin Binary" script,
# or Xcode reports a build cycle.
embed = app.new_copy_files_build_phase('Embed Foundation Extensions')
embed.symbol_dst_subfolder_spec = :plug_ins
embed.add_file_reference(ext.product_reference, true).settings = { 'ATTRIBUTES' => ['RemoveHeadersOnCopy'] }
thin = app.build_phases.index { |p| p.respond_to?(:name) && p.name == 'Thin Binary' }
if thin
  app.build_phases.delete(embed)
  app.build_phases.insert(thin, embed)
end
app.add_dependency(ext)

# The app needs the same App Group to read the screen from the extension.
app_entitlements = File.join(dir, 'Runner', 'Runner.entitlements')
plist = File.exist?(app_entitlements) ? Xcodeproj::Plist.read_from_path(app_entitlements) : {}
groups = plist['com.apple.security.application-groups'] || []
plist['com.apple.security.application-groups'] = (groups + [APP_GROUP]).uniq
Xcodeproj::Plist.write_to_path(plist, app_entitlements)
runner_group = project.main_group.find_subpath('Runner', false)
runner_group.new_reference('Runner.entitlements') if runner_group && runner_group.files.none? { |f| f.path == 'Runner.entitlements' }
app.build_configurations.each { |c| c.build_settings['CODE_SIGN_ENTITLEMENTS'] = 'Runner/Runner.entitlements' }

project.save
puts "Added #{EXT_NAME} (#{EXT_BUNDLE}, version #{name} build #{build}) and the App Group #{APP_GROUP}."
