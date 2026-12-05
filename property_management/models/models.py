# from odoo import models, fields, api


# class property_management(models.Model):
#     _name = 'property_management.property_management'
#     _description = 'property_management.property_management'

#     name = fields.Char()
#     value = fields.Integer()
#     value2 = fields.Float(compute="_value_pc", store=True)
#     description = fields.Text()
#
#     @api.depends('value')
#     def _value_pc(self):
#         for record in self:
#             record.value2 = float(record.value) / 100



from odoo import models, fields


class PropertyBuilding(models.Model):
    _name = 'property.building'
    _description = 'Property / Building'

    name = fields.Char(string='Property Name', required=True)
    address = fields.Text(string='Location / Address')
    property_type = fields.Selection([
        ('apartment', 'Apartment Block'),
        ('residential', 'Residential House / Estate'),
        ('commercial', 'Commercial Building'),
    ], string='Property Type', default='apartment', required=True)
    unit_ids = fields.One2many('property.unit', 'building_id', string='Rental Units')


class PropertyUnit(models.Model):
    _name = 'property.unit'
    _description = 'Rental Unit / Apartment'

    name = fields.Char(string='Unit Number / Name', required=True)
    building_id = fields.Many2one('property.building', string='Building', required=True, ondelete='cascade')
    bedrooms = fields.Integer(string='Bedrooms', default=1)
    monthly_rent = fields.Float(string='Monthly Rent', required=True)
    status = fields.Selection([
        ('available', 'Available'),
        ('occupied', 'Occupied'),
        ('maintenance', 'Under Maintenance'),
    ], string='Status', default='available', required=True)
    tenant_id = fields.Many2one('res.partner', string='Current Tenant')

