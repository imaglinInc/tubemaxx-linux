project(
  'tubemaxx',
  version: '1.0.0',
  meson_version: '>= 0.59',
  license: 'MIT',
)

# TubeMaxx is a Python + GTK4 application.  Meson only installs files:
#   bin/tubemaxx                              launcher script
#   share/tubemaxx/python/tubemaxx/           GTK4 interface package
#   share/tubemaxx/python/tubemaxx_backend/   download engine package
#   share/tubemaxx/hero.svg, bolt.svg         bundled artwork
#   share/applications/, share/icons/, share/metainfo/

datadir = get_option('datadir')
bindir = get_option('bindir')
libdir = get_option('libdir')
tubemaxx_datadir = datadir / 'tubemaxx'
tubemaxx_python_dir = tubemaxx_datadir / 'python'

install_subdir(
  'src/tubemaxx',
  install_dir: tubemaxx_python_dir,
  exclude_directories: ['__pycache__'],
)
install_subdir(
  'src/tubemaxx_backend',
  install_dir: tubemaxx_python_dir,
  exclude_directories: ['__pycache__'],
)

install_data(
  'data/hero.svg',
  'data/bolt.svg',
  install_dir: tubemaxx_datadir,
)
install_data(
  'data/me.imaglin.TubeMaxx.desktop',
  install_dir: datadir / 'applications',
)
install_data(
  'data/me.imaglin.TubeMaxx.metainfo.xml',
  install_dir: datadir / 'metainfo',
)
install_data(
  'data/icons/hicolor/scalable/apps/me.imaglin.TubeMaxx.svg',
  install_dir: datadir / 'icons/hicolor/scalable/apps',
)
install_data(
  'backend-requirements.txt',
  install_dir: tubemaxx_datadir,
)

launcher_configuration = configuration_data()
launcher_configuration.set('DATADIR', get_option('prefix') / datadir)
launcher_configuration.set('LIBDIR', get_option('prefix') / libdir)
configure_file(
  input: 'packaging/tubemaxx-launcher.sh.in',
  output: 'tubemaxx',
  configuration: launcher_configuration,
  install: true,
  install_dir: bindir,
  install_mode: 'rwxr-xr-x',
)
